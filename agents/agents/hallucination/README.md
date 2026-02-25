# Hallucination Detection

Shared module for detecting hallucinations in LLM responses.

- **Voice agents**: Classifier runs in parallel with TTS; interrupts and corrects if hallucination detected
- **Chat agents**: Classifier runs before sending response; regenerates if hallucination detected

## Usage

### Chat Agent

```python
from agents.hallucination import classify_hallucination, HallucinationResult, Severity

result = await classify_hallucination(messages)
if result.is_hallucination and result.severity == Severity.HIGH:
    # Regenerate response with correction context
```

### Voice Agent

Voice agents use the shared classifier with a voice-specific handler for interruption:

```python
from agents.hallucination import classify_hallucination
from voice.pipeline.hallucination import HallucinationHandler, CorrectionState
```

## Components

### `classify_hallucination(messages) -> HallucinationResult`

The core classifier function used by both voice and chat agents.

```python
async def classify_hallucination(messages: List[OpenAIMessage]) -> HallucinationResult:
    # Input: Full conversation history, last message is the one to check
    # Output: HallucinationResult with severity
```

### `HallucinationResult`

```python
class HallucinationResult(BaseModel):
    is_hallucination: bool
    reason: Optional[str] = None           # Why it's a hallucination
    problematic_text: Optional[str] = None # The problematic content
    severity: Optional[Severity] = None    # HIGH, LOW, or NONE
```

### `Severity`

```python
class Severity(str, Enum):
    HIGH = "high"    # Invented information, false action claims - must correct
    LOW = "low"      # Policy contradictions, minor details - log only
    NONE = "none"    # No hallucination detected
```

## Voice-Specific Components

Located in `voice/pipeline/hallucination/`:

### `HallucinationHandler`

Orchestrates the detection and correction flow for voice agents.

```python
HallucinationHandler(
    classifier_fn,      # async (messages) -> HallucinationResult
    interrupt_fn,       # async () -> None - stops current speech
    say_fn,             # async (str) -> None - speaks correction message
    generate_reply_fn,  # async (result) -> None - generates corrected reply
    correction_message, # str - what to say when hallucination detected
    enabled,            # bool - toggle detection on/off
)
```

#### Properties

| Property | Type | Description |
|----------|------|-------------|
| `enabled` | `bool` | Whether detection is active (can be toggled at runtime) |
| `state` | `CorrectionState` | Current state: `IDLE`, `CORRECTING`, or `AWAITING_CORRECTION` |
| `is_correcting` | `bool` | True if state is not `IDLE` |
| `pending_correction` | `bool` | True if state is `AWAITING_CORRECTION` |
| `current_result` | `HallucinationResult?` | The detection result (available during correction) |

### `CorrectionState`

State machine for the voice correction flow:

```python
class CorrectionState(Enum):
    IDLE = "idle"                        # Not correcting
    CORRECTING = "correcting"            # Interrupted, speaking "hold on"
    AWAITING_CORRECTION = "awaiting"     # Waiting for corrected reply to commit
```

## Voice Flow

```
LLM generates response
        │
        ├─ TTS starts playing audio
        │
        ├─ Classifier runs in parallel
        │
        ├─ If HIGH severity hallucination:
        │     ├─ Interrupt audio
        │     ├─ Say "Actually, hold on..." (logged to transcript)
        │     └─ Generate corrected response (logged with hallucination details)
        │
        └─ If no hallucination: original response logged
```

**Voice transcript contains:** All spoken messages including "hold on" and correction.

## Chat Flow

```
LLM generates response (not yet sent)
        │
        ├─ Classifier runs
        │
        ├─ If HIGH severity hallucination:
        │     └─ Regenerate with correction context (internal, not in transcript)
        │
        └─ Send final response (original or corrected)
```

**Chat transcript contains:** Only the final response. If corrected:
- Original hallucinated response is **not** in transcript
- Correction prompt is **not** in transcript (internal only)
- No "hold on" message (not applicable to chat)
- Only the corrected response with hallucination details

## Message Logging

Hallucination details are logged **only on the correction message** (same format for both voice and chat):

| Field | Type | Description |
|-------|------|-------------|
| `hallucination_detected` | `boolean` | `true` on correction messages, `false` otherwise |
| `hallucination_reason` | `string` | Why the original was flagged (only on corrections) |
| `hallucination_full_text` | `string` | The problematic text from original (only on corrections) |

**Voice:** If the correction is not spoken (e.g., user interrupts before it plays), no hallucination details are logged.

**Chat:** The corrected response is always sent (no interruption possible), so details are always logged when a correction occurs.

## Limitations

- **Voice: Not supported for realtime models** (OPENAI_REALTIME) - they bypass the LLM+TTS pipeline
- **Voice: Short messages may complete before detection** - if audio finishes before classifier returns, no interruption occurs but correction still generated
