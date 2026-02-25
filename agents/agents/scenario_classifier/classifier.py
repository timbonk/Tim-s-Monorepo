import asyncio
import contextlib
import json
import time
from typing import Any

from shared.schemas import OpenAIMessage
from shared.utils.vault import Service, setup_service_secrets

from agents.scenario_classifier.types import ScenarioSection
from clients.router import SUPPORTED_MODELS, router
from logger import GlobalLogger

from .constants import (
    DEFAULT_BACKUP_MODEL,
    DEFAULT_PRIMARY_MODEL,
    FINETUNED_CLASSIFIER_MODELS,
    LEGACY_SCENARIO_ROUTER_SYSTEM_PROMPT,
    NO_SCENARIO,
    SCENARIO_PICK_RESPONSE_FORMAT,
    SCENARIO_ROUTER_SYSTEM_PROMPT,
)
from .runtime_condition import evaluate_runtime_condition_expr
from .types import ScenarioDecision, ScenarioPicks, SystemPromptConfig

setup_service_secrets(Service.AGENTS)


def _resolve_model(desired: str | None, default: str) -> str:
    """Return a supported model name or fall back to default.

    - If desired is falsy, returns default.
    - If desired is not in SUPPORTED_MODELS, logs a warning and returns default.
    """
    if not desired:
        return default
    if desired not in SUPPORTED_MODELS:
        GlobalLogger.warning(
            f"[ScenarioClassifier] Unknown classifier model '{desired}'; falling back to '{default}'"
        )
        return default
    return desired


async def classify_scenarios(
    cfg: SystemPromptConfig,
    history: list[OpenAIMessage],
    already_active_ids: set[str] | None = None,
    variable_store: dict[str, Any] | None = None,
) -> ScenarioDecision:
    """Classify which scenarios to inject for this turn.

    - Reuses the same prompt and parsing logic previously in the sidecar.
    - Filters out invalid ids and those already active.
    - Returns ids to inject now plus reasons, and the union of active scenarios.
    - Uses hedging: fires backup gemini-2.0-flash request after hedging_delay_ms and takes first response.
    """
    start_time = time.perf_counter()
    already_active_ids = already_active_ids or set()
    variables = variable_store or {}
    try:
        all_scenarios: list[ScenarioSection] = cfg.scenarios or []
        # Pre-filter: exclude already-injected scenarios before runtime evaluation
        candidate_pool = [s for s in all_scenarios if s.id not in already_active_ids]
        eligible_scenarios = []
        ineligible_ids: list[str] = []
        # Per-turn observability: aggregate evaluator reason labels (e.g. expr_false, eval_error).
        # This helps debug gating behavior without logging one line per scenario.
        eligibility_reason_counts: dict[str, int] = {}

        for scenario in candidate_pool:
            eligible, reason = evaluate_runtime_condition_expr(
                scenario.runtime_condition_expr or "",
                variables,
            )
            GlobalLogger.info(f"[ScenarioClassifier] Evaluated runtime condition for {scenario.name}, eligible: {eligible}, reason: {reason}")
            eligibility_reason_counts[reason] = eligibility_reason_counts.get(reason, 0) + 1
            if eligible:
                eligible_scenarios.append(scenario)
            else:
                ineligible_ids.append(scenario.id)

        valid_ids = {s.id for s in eligible_scenarios}
        scenarios_block = "\n".join(
            [f"- id: {s.id} | name: {s.name} | summary: {s.summary}" for s in eligible_scenarios]
        )
        transcript = OpenAIMessage.get_conv_history_str(history)

        if not valid_ids:
            GlobalLogger.info(
                "[ScenarioClassifier] No eligible scenarios; skipping model call",
                extra={
                    "eligible_count": 0,
                    "total_scenarios": len(all_scenarios),
                    "already_active_count": len(already_active_ids),
                    "candidate_pool_count": len(candidate_pool),
                    "ineligible_count": len(ineligible_ids),
                    "ineligible_ids": ineligible_ids,
                    "eligibility_reasons": eligibility_reason_counts,
                },
            )
            return {
                "active_scenarios": set(already_active_ids),
                "inject_ids": [],
            }

        # Get model configuration from SystemPromptConfig (with defaults + router-level validation)
        primary_model = _resolve_model(cfg.classifier_primary_model, DEFAULT_PRIMARY_MODEL)
        backup_model = _resolve_model(cfg.classifier_backup_model, DEFAULT_BACKUP_MODEL)

        active = ",".join(sorted(already_active_ids)) or "(none)"

        # Pull correlation IDs from GlobalLogger context (set by entrypoint/worker)
        metadata = {"pipeline": "scenario_classifier", **GlobalLogger.get_llm_metadata()}

        # Helper function to make LLM call (per-model flow)
        async def _call_llm(model: str, model_label: str):
            GlobalLogger.info(
                "[ScenarioClassifier] Calling model",
                extra={
                    "model_label": model_label,
                    "model": model,
                },
            )
            is_finetuned = model in FINETUNED_CLASSIFIER_MODELS

            kwargs: dict = {}
            if is_finetuned:
                system_prompt = SCENARIO_ROUTER_SYSTEM_PROMPT
                user = (
                    f"Available Scenarios (id | name | summary):\n{scenarios_block}\n\n"
                    f"Already Active Scenario IDs: {active}\n\n"
                    f"Dialog:\n{transcript}"
                )
            else:
                # For legacy (non-finetuned) models, include variable context as JSON and request structured output
                system_prompt = LEGACY_SCENARIO_ROUTER_SYSTEM_PROMPT
                variables_json = json.dumps(variables) if variables else "{}"
                user = (
                    f"Available Scenarios (id | name | summary):\n{scenarios_block}\n\n"
                    f"Current Variable Values: {variables_json}\n\n"
                    f"Dialog:\n{transcript}"
                )
                kwargs["response_format"] = SCENARIO_PICK_RESPONSE_FORMAT

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user},
            ]

            resp = await router.acompletion(
                model=model,
                messages=messages,
                temperature=0.0,
                metadata={**metadata, "model_label": model_label},
                **kwargs,
            )
            GlobalLogger.info(
                "[ScenarioClassifier] Model call completed",
                extra={
                    "model_label": model_label,
                    "model": model,
                    "messages": json.dumps(messages),
                    "response": resp.choices[0].message.content,
                },
            )
            return resp, is_finetuned

        enable_hedging = bool(cfg.enable_classifier_hedging)
        hedging_delay_ms = int(cfg.classifier_hedging_delay_ms)

        if enable_hedging:
            # Hedging strategy: fire primary, then backup after delay, take first successful response
            primary_label = f"primary:{primary_model}"
            backup_label = f"backup:{backup_model}"
            primary_task = asyncio.create_task(_call_llm(primary_model, primary_label))

            # Fire backup request after hedging_delay_ms
            async def _hedged_backup():
                await asyncio.sleep(hedging_delay_ms / 1000.0)
                return await _call_llm(backup_model, backup_label)

            backup_task = asyncio.create_task(_hedged_backup())
            tasks = [primary_task, backup_task]

            try:
                # Helper to check if task succeeded and return result
                def try_get_result(task, label):
                    if not task.done():
                        return None
                    try:
                        resp, is_finetuned = task.result()
                        return resp, is_finetuned, label
                    except Exception as e:
                        GlobalLogger.warning(
                            "[ScenarioClassifier] Model call failed",
                            extra={
                                "model_label": label,
                                "error": str(e),
                            },
                        )
                        return None

                # Wait for first successful response
                resp = None
                winner_label = None
                winner_is_finetuned = False

                while resp is None:
                    # Check completed tasks FIRST before waiting for more
                    for task, label in [(primary_task, primary_label), (backup_task, backup_label)]:
                        result = try_get_result(task, label)
                        if result:
                            resp, winner_is_finetuned, winner_label = result
                            break

                    # If we got a response, exit
                    if resp is not None:
                        break

                    # Check if we have any incomplete tasks
                    incomplete_tasks = [t for t in tasks if not t.done()]

                    if incomplete_tasks:
                        # Wait for next completion
                        await asyncio.wait(incomplete_tasks, return_when=asyncio.FIRST_COMPLETED)
                    else:
                        # Both tasks completed but no success - both failed
                        GlobalLogger.error(
                            "[ScenarioClassifier] Both primary and backup failed"
                        )
                        await primary_task  # Re-raise primary error

                # Extract model and hedging winner from label (format: "primary:model" or "backup:model")
                hedging_winner, winner_model = winner_label.split(":", 1)
            finally:
                # Always cancel any still-running tasks (including on cancellation)
                for task in tasks:
                    if not task.done():
                        task.cancel()
                        with contextlib.suppress(asyncio.CancelledError, Exception):
                            await task
        else:
            # No hedging - just use primary
            primary_label = f"primary:{primary_model}"
            resp, winner_is_finetuned = await _call_llm(primary_model, primary_label)
            winner_model = primary_model
            hedging_winner = None

        # Parse model output based on the winning model's flow type
        if winner_is_finetuned:
            content: str = (resp.choices[0].message.content or "").strip()

            def _parse_ids_from_text(text: str, valid: set[str]) -> list[str]:
                """Parse canonical format: comma-separated IDs or NO_SCENARIO (no JSON fallback)."""
                s = (text or "").strip()
                if not s:
                    return []
                # Treat explicit NO_SCENARIO label as empty (used by training scripts)
                if s.upper() == NO_SCENARIO:
                    return []
                # Primary: comma-separated, case-insensitive match to known IDs (return canonical casing)
                lower_to_valid = {vid.lower(): vid for vid in valid}
                comma_tokens = [tok.strip() for tok in s.split(",") if tok.strip()]
                picks: list[str] = []
                for tok in comma_tokens:
                    canon = lower_to_valid.get(tok.lower())
                    if canon:
                        picks.append(canon)
                return picks

            inject_ids: list[str] = _parse_ids_from_text(content, valid_ids)
        else:
            content_raw: str = resp.choices[0].message.content or "{}"
            inject_ids = []
            try:
                obj = json.loads(content_raw)
                picks = ScenarioPicks.model_validate(obj)
                for p in picks.picks:
                    pid = (p.id or "").strip()
                    if pid:
                        inject_ids.append(pid)
            except Exception as e:
                GlobalLogger.error(
                    f"[ScenarioClassifier] JSON parse/validate failed: {e}; raw={content_raw[:200]}"
                )

        ineligible_or_unknown_picks: list[str] = [pid for pid in inject_ids if pid not in valid_ids]
        new_ids: list[str] = [pid for pid in inject_ids if pid in valid_ids and pid not in already_active_ids]

        # Calculate latency
        latency_ms = round((time.perf_counter() - start_time) * 1000, 3)

        # Extract token usage from the winning response, when available
        usage = getattr(resp, "usage", None)
        prompt_tokens = None
        completion_tokens = None
        total_tokens = None
        if usage is not None:
            prompt_tokens = getattr(usage, "prompt_tokens", None)
            completion_tokens = getattr(usage, "completion_tokens", None)
            total_tokens = getattr(usage, "total_tokens", None)
        # Log comprehensive metrics for dashboard
        GlobalLogger.info(
            "[ScenarioClassifier] Classification complete",
            extra={
                "model_used": winner_model,
                "latency_ms": latency_ms,
                "hedging_enabled": enable_hedging,
                "hedging_winner": hedging_winner,
                "primary_model": primary_model,
                "backup_model": backup_model if enable_hedging else None,
                "total_scenarios": len(all_scenarios),
                "already_active_count": len(already_active_ids),
                "candidate_pool_count": len(candidate_pool),
                "eligible_scenarios": len(valid_ids),
                "ineligible_scenarios": len(ineligible_ids),
                "ineligible_ids": ineligible_ids,
                "eligibility_reasons": eligibility_reason_counts,
                "scenarios_detected": len(new_ids),
                "scenarios_active": len(already_active_ids) + len(new_ids),
                "ineligible_or_unknown_picks": ineligible_or_unknown_picks,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens,
            },
        )

        return {
            "active_scenarios": set(already_active_ids) | set(new_ids),
            "inject_ids": new_ids,
        }
    except Exception as e:
        GlobalLogger.error(
            "[ScenarioClassifier] Classification failed",
            extra={
                "error": str(e),
            },
        )
        return {
            "active_scenarios": set(already_active_ids or set()),
            "inject_ids": [],
        }
