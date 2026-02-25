EXTRA_ADDITIONS_USER_TEMPLATE = """
<user_message>
{user_message}
</user_message>
"""

BACKGROUND_TASK_RETURN_TEMPLATE = """

<background_task_result name = {name}>
{result}
</background_task_result>
"""

KEYPAD_INPUT_TEMPLATE = """

<keypad_inputs_statuses>
{keypad_inputs_statuses}
</keypad_inputs_statuses>
"""

BACKGROUND_TASK_TEMPLATE = """
<toolcall name = {name}>
This tool call is taking a while to complete and is being run in the background.
You can continue to respond to the user, and you will be notified when the tool call is complete.
</toolcall>
"""

