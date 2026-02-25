from shared.schemas import OpenAIMessage, TextInput

INACTIVITY_MESSAGES = [
    OpenAIMessage(role="assistant", content=[TextInput(text="I just want to check if you are still around. Please let me know so that I can assist you further.")]),
    OpenAIMessage(role="assistant", content=[TextInput(text="I am happy to wait around for another minute before closing this conversation. Please know you can always initiate this chat again.")]),
]
