# import asyncio
# import os
# from pathlib import Path
# import sys
# import logging
# from dotenv import load_dotenv
# from typing import Annotated, Any, Generator


# logger = logging.getLogger(__name__)

# project_root = Path(__file__).parent.parent.parent
# logger.info(f"Project root: {project_root}")
# sys.path.insert(0, str(project_root))

# load_dotenv(override=True)
# ENV = "local"
# os.environ['ENV'] = ENV
# os.environ['DISABLE_EOU_S3_LOGGING'] = "1"  # Disable S3 logging during tests

# import pytest
# from livekit import rtc
# from livekit.agents import llm, stt, tts, utils, tokenize
# from livekit.plugins import deepgram, openai, elevenlabs, cartesia
# from litellm import Router
# from clients.router import model_list
# from plugins.litellm.llm import LLM
# from agents.base.types import Models
# from voice.pipeline.elevenlabs.elevenlabs_tts import VoiceWithSpeed, CustomVoiceSettings, DEFAULT_ELEVENLABS_VOICE_SETTINGS
# from voice.pipeline.tts.cartesia_constants import DEFAULT_MODEL as CARTESIA_DEFAULT_MODEL
# from voice.constants import ELEVEN_LABS_DEFAULT_VOICE_ID, CARTESIA_DEFAULT_VOICE_ID, OPENAI_DEFAULT_VOICE_ID
# from shared.utils.vault import setup_secrets
# from .utils.vad_utils import get_global_vad
# from livekit.plugins.google import LLM as GoogleLLM

# setup_secrets()

# @pytest.fixture(scope="class")
# def current_event_loop() -> Generator[asyncio.AbstractEventLoop, Any, None]:
#     yield asyncio.get_event_loop()

# @pytest.fixture(scope="class")
# def ctx() -> Generator[None, Any, None]:
#     utils.http_context._new_session_ctx()
#     try:
#         yield None
#     finally:
#         utils.http_context._close_http_ctx()

# class CustomFunctionContext(llm.FunctionContext):
#     def __init__(self):
#         super().__init__()
#         self.called_count = 0

#     @llm.ai_callable()
#     async def get_weather(
#         self,
#         location: Annotated[
#             str, llm.TypeInfo(description="The location to get the weather for")
#         ],
#     ):
#         """Called when the user asks about the weather. This function will return the weather for the given location."""
#         self.called_count += 1
#         return f"The weather in {location} is sunny. It's 25 degrees celsius and clear."

# MODEL_NAME_MODEL_MAP: dict[str, Models] = {
#     "gpt-4o-mini": Models.GPT_4O_MINI,
#     "azure/gpt-4o-mini": Models.GPT_4O_MINI,
#     "gpt-4o": Models.GPT_4O,
#     "azure/gpt-4o": Models.GPT_4O,
#     "claude-3-5-sonnet": Models.CLAUDE_3_5_SONNET,
#     "anthropic/claude-3-5-sonnet-latest": Models.CLAUDE_3_5_SONNET,
#     "claude-3-7-sonnet": Models.CLAUDE_3_7_SONNET,
#     "bedrock/claude-3-7-sonnet": Models.CLAUDE_3_7_SONNET,
#     "o3-mini": Models.O3_MINI,
#     "gemini-2.0-flash": Models.GEMINI_2_0_FLASH,
#     "gemini-2.5-pro": Models.GEMINI_2_5_PRO,
#     "gpt-4.1": Models.GPT_4_1,
#     "gpt-4.1-mini": Models.GPT_4_1_MINI,
#     "gpt-4.1-nano": Models.GPT_4_1_NANO,
# }

# async def get_text_from_stream(stream: llm.LLMStream) -> str:
#     content = ""
#     try:
#         async for chunk in stream:
#             if not chunk.choices:
#                 continue

#             chunk_content = chunk.choices[0].delta.content
#             if chunk_content is None:
#                 continue

#             content += chunk_content
#     finally:
#         await stream.aclose()
#     return content

# class TestProviders:
#     def test_llms(self, current_event_loop: asyncio.AbstractEventLoop, ctx: None):
#         router = Router(model_list=model_list)
#         original_chat_ctx = llm.ChatContext()
#         original_chat_ctx.messages.append(llm.ChatMessage(role="system", content="You are a helpful assistant that knows how to check the weather for any location in the world"))
#         original_chat_ctx.messages.append(llm.ChatMessage(role="user", content="How is the weather in Tokyo?"))
#         fnc_ctx = CustomFunctionContext()

#         for model_info in model_list:
#             called_count = fnc_ctx.called_count
#             model_name = model_info["model_name"]
#             model = MODEL_NAME_MODEL_MAP[model_name]
#             assert model is not None, f"Model {model_name} not found in MODEL_NAME_MODEL_MAP"

#             logger.info(f"=> Testing model: {model_name}")
#             if model.is_reasoning:
#                 llm_obj = LLM(model=model, temperature=1, router=router)
#             elif model.is_gemini():
#                 llm_obj = GoogleLLM(model=model, temperature=0.0, api_key=os.getenv("GEMINI_API_KEY"))
#             else:
#                 llm_obj = LLM(model=model, temperature=0.0, router=router)
#             chat_ctx = original_chat_ctx.copy()

#             async def run_llm(prev_text: str = "") -> str:
#                 stream = llm_obj.chat(chat_ctx=chat_ctx, fnc_ctx=fnc_ctx)
#                 new_text = await get_text_from_stream(stream)
#                 combined_text = f"{prev_text.strip()}\n{new_text.strip()}".strip()
#                 called_fncs = stream.execute_functions()
#                 if not called_fncs:
#                     return combined_text

#                 for called_fnc in called_fncs:
#                     try:
#                         await called_fnc.task
#                     except Exception as e:
#                         logger.exception(
#                             f"Error executing ai function: {called_fnc.call_info.function_info.name}",
#                             exc_info=e,
#                         )
#                         raise e

#                 tool_calls_info = []
#                 tool_calls_results = []

#                 for called_fnc in called_fncs:
#                     if called_fnc.result is None and called_fnc.exception is None:
#                         continue

#                     tool_calls_info.append(called_fnc.call_info)
#                     tool_calls_results.append(
#                         llm.ChatMessage.create_tool_from_called_function(called_fnc)
#                     )

#                 if not tool_calls_info:
#                     return combined_text

#                 extra_tools_messages = [
#                     llm.ChatMessage.create_tool_calls(tool_calls_info, text=new_text)
#                 ]
#                 extra_tools_messages.extend(tool_calls_results)
#                 chat_ctx.messages.extend(extra_tools_messages)
#                 return await run_llm(combined_text)

#             text = current_event_loop.run_until_complete(run_llm())
#             logger.info(f"=> Text from {model_name}: {text}")
#             assert fnc_ctx.called_count == called_count + 1
#             assert "25" in text

#     def test_stts(self, current_event_loop: asyncio.AbstractEventLoop, ctx: None):
#         stts_dict: dict[str, stt.STT] = {
#             "deepgram": deepgram.STT(
#                 model="nova-3-general",
#             ),
#             "openai": openai.STT(
#                 model="whisper-1",
#             ),
#         }

#         tts_obj = elevenlabs.TTS(
#             encoding="pcm_16000",
#         )

#         async def say(text: str) -> list[rtc.AudioFrame]:
#             nonlocal tts_obj

#             tts_stream = tts_obj.stream()
#             tts_stream.push_text(text)
#             tts_stream.end_input()

#             frames: list[rtc.AudioFrame] = []
#             async for audio in tts_stream:
#                 frames.append(audio.frame)
#             return frames

#         frames = current_event_loop.run_until_complete(say("hi, how are you?"))
#         logger.info(f"=> Frames: {len(frames)}")
#         last_frame = frames[-1]

#         for i in range(50):
#             silence_frame = rtc.AudioFrame.create(
#                 sample_rate=last_frame.sample_rate,
#                 num_channels=last_frame.num_channels,
#                 samples_per_channel=last_frame.samples_per_channel,
#             )
#             frames.append(silence_frame)
#             frames.insert(0, silence_frame)

#         for stt_name, stt_obj in stts_dict.items():
#             if not stt_obj.capabilities.streaming:
#                 stt_obj = stt.StreamAdapter(stt=stt_obj, vad=get_global_vad())

#             async def get_text_from_stream() -> str:
#                 nonlocal frames
#                 nonlocal stt_obj

#                 stt_stream = stt_obj.stream()
#                 for frame in frames:
#                     stt_stream.push_frame(frame)
#                 stt_stream.end_input()

#                 text = ""
#                 async for ev in stt_stream:
#                     if ev.type == stt.SpeechEventType.FINAL_TRANSCRIPT:
#                         new_text = ev.alternatives[0].text
#                         if not new_text:
#                             continue
#                         text = " ".join(f"{text} {new_text.strip()}".strip().lower().split())
#                 return text

#             text = current_event_loop.run_until_complete(get_text_from_stream())
#             logger.info(f"=> Text from {stt_name}: {text}")
#             assert bool(text)
#             assert "hi" in text, f"Text from {stt_name}: {text}"
#             assert "how are you" in text, f"Text from {stt_name}: {text}"

#     def test_ttss(self, current_event_loop: asyncio.AbstractEventLoop, ctx: None):
#         tts_dict: dict[str, tts.TTS] = {
#             "elevenlabs": elevenlabs.TTS(
#                 voice=VoiceWithSpeed(
#                     id=ELEVEN_LABS_DEFAULT_VOICE_ID,
#                     name="Test agent",
#                     category="premade",
#                     settings=DEFAULT_ELEVENLABS_VOICE_SETTINGS
#                 ),
#                 model="eleven_multilingual_v2",
#                 encoding="pcm_16000",
#             ),
#             "cartesia": cartesia.TTS(
#                 voice=CARTESIA_DEFAULT_VOICE_ID,
#                 model=CARTESIA_DEFAULT_MODEL,
#             ),
#             "openai": openai.TTS(
#                 model="tts-1-hd",
#                 voice=OPENAI_DEFAULT_VOICE_ID,
#             ),
#         }

#         stt_obj = deepgram.STT(
#             model="nova-3-general",
#         )

#         for tts_name, tts_obj in tts_dict.items():
#             if not tts_obj.capabilities.streaming:
#                 tts_obj = tts.StreamAdapter(tts=tts_obj, sentence_tokenizer=tokenize.basic.SentenceTokenizer())

#             async def say(text: str) -> list[rtc.AudioFrame]:
#                 nonlocal tts_obj

#                 tts_stream = tts_obj.stream()
#                 tts_stream.push_text(text)
#                 tts_stream.end_input()

#                 frames: list[rtc.AudioFrame] = []
#                 async for audio in tts_stream:
#                     frames.append(audio.frame)
#                 return frames

#             frames = current_event_loop.run_until_complete(say("hi, how are you?"))
#             logger.info(f"=> Frames from {tts_name}: {len(frames)}")

#             assert len(frames) > 0
#             last_frame = frames[-1]

#             for i in range(25):
#                 silence_frame = rtc.AudioFrame.create(
#                     sample_rate=last_frame.sample_rate,
#                     num_channels=last_frame.num_channels,
#                     samples_per_channel=last_frame.samples_per_channel,
#                 )
#                 frames.append(silence_frame)
#                 frames.insert(0, silence_frame)

#             async def get_text_from_stream() -> str:
#                 nonlocal frames
#                 nonlocal stt_obj

#                 stt_stream = stt_obj.stream()
#                 for frame in frames:
#                     stt_stream.push_frame(frame)
#                 stt_stream.end_input()

#                 text = ""
#                 async for ev in stt_stream:
#                     if ev.type == stt.SpeechEventType.FINAL_TRANSCRIPT:
#                         new_text = ev.alternatives[0].text
#                         if not new_text:
#                             continue
#                         text = " ".join(f"{text} {new_text.strip()}".strip().lower().split())
#                 return text

#             text = current_event_loop.run_until_complete(get_text_from_stream())
#             logger.info(f"=> Text from {tts_name}: {text}")
#             assert bool(text)
#             assert "hi" in text, f"Text from {tts_name}: {text}"
#             assert "how are you" in text, f"Text from {tts_name}: {text}"
