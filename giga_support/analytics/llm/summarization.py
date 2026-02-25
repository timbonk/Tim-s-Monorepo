from litellm import completion 
from analytics.llm.prompts.create_summarization import SYSTEM_PROMPT, user_template
from analytics.llm.models import SummarizationPromptResponse
from enums import LLM
import json 

def get_summarization_prompt(
    what_does_user_want_to_know: str,
    *,
    ticket_filter_config: dict | None = None,
) -> SummarizationPromptResponse:
    """Generate a summarisation prompt tailored to the analyst's question.

    Args:
        what_does_user_want_to_know: Natural-language question from analyst.
        ticket_filter_config: The exact Elastic filter JSON that will be applied to
            the ticket search. Providing this gives the LLM context about the
            subset of tickets it will see so it can extract the right feature.
    """

    context_msg = (
        f"The following Elastic filter will be applied to select tickets:\n```json\n{json.dumps(ticket_filter_config, indent=2)}\n```"
        if ticket_filter_config else
        "No additional Elastic filter was provided."
    )

    response = completion(
        model=LLM.O3,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_template.format(
                user_query=what_does_user_want_to_know,
                elastic_filter_json=context_msg,
            )},
        ],
        response_format=SummarizationPromptResponse,
    )

    # parse the respnose
    response: str = response.choices[0].message.content
    response = json.loads(response)
    response = SummarizationPromptResponse(**response)

    return response