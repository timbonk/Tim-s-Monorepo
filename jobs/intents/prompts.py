LABEL_CLUSTER_SYSTEM_PROMPT = (
    "You are an expert taxonomy builder. Produce one concise, clear, non-overlapping subintent label. "
    "Constraints: label must be snake_case (lowercase, words separated by underscores), 2–4 words, "
    "unique among siblings, no PII, no confidential data, avoid brand names unless consistently used "
    "in samples, avoid redundancy and boilerplate. Return ONLY a JSON object matching the schema: "
    "{\"label\": string, \"rationale\": string}. Do not include extra text or markdown."
)

LABEL_CLUSTER_USER_TEMPLATE = (
    "We are generating labels for subintent level {level}.\n"
    "Parent intent: {parent_intent}\n"
    "Existing parent path (if any): {parent_path}\n\n"
    "Here are up to 10 representative summaries from this cluster:\n"
    "{examples}\n\n"
    "Task: Based on these examples, output ONLY a JSON object with keys \"label\" (string) "
    "and \"rationale\" (1–2 sentences)."
)

# Fixed summarization prompt used for ticket summaries in subintent generation
SUBINTENT_SUMMARIZATION_PROMPT = (
    "You are creating short summaries of customer-agent interactions to support clustering. "
    "Summarize the core issue and any concrete actions taken in 1–2 sentences. "
    "Avoid PII, brand names (unless directly relevant), and boilerplate. Be specific, concise, and factual."
)


