from haystack import Pipeline
from haystack.components.builders import ChatPromptBuilder
from haystack.components.routers import ConditionalRouter
from haystack_experimental.components.retrievers import ChatMessageRetriever
from haystack_experimental.components.writers import ChatMessageWriter
from haystack.components.joiners import ListJoiner
from haystack.dataclasses import ChatMessage

from config import *
from components import *



class ChatSearch:
    def __init__(self, llm_model, chat_memory=None):
        assert chat_memory is not None, "Must provide chat_memory!"
        self._chat_memory = chat_memory
        self._pipeline = self._setup_pipeline(llm_model)



    def _setup_pipeline(self, ans_generator):
        self.memory_retriever = ChatMessageRetriever(self._chat_memory)
        self.memory_writer = ChatMessageWriter(self._chat_memory)
        memory_joiner = ListJoiner(List[ChatMessage])

        sql_query = SQLQuery(DB_PATH)

        # Prompt Builder
        ans_prompt_builder = ChatPromptBuilder(variables=["question", "sql_results", "memories", "table1", "table2", "table3"],
                                           required_variables=["table1", "table2", "table3"])

        # Router
        ans_router = ConditionalRouter(ANS_ROUTES, unsafe=True)

        # Add component
        pipeline = Pipeline()
        pipeline.add_component("memory_retriever", self.memory_retriever)
        pipeline.add_component("memory_writer", self.memory_writer)
        pipeline.add_component("memory_joiner", memory_joiner)
        pipeline.add_component("sql_query", sql_query)
        pipeline.add_component("ans_generator", ans_generator)
        pipeline.add_component("ans_prompt_builder", ans_prompt_builder)
        pipeline.add_component("ans_router", ans_router)

        # Connect component
        # Connect message history to writer and retriever to prompt builder
        pipeline.connect("memory_joiner", "memory_writer.messages")
        pipeline.connect("memory_retriever", "ans_prompt_builder.memories")

        # connect prompt to ans generator and generator to router
        pipeline.connect("ans_prompt_builder", "ans_generator")
        pipeline.connect("ans_generator.replies", "ans_router.replies")

        # connect router to possible outputs
        pipeline.connect("ans_router.generate_sql_query", "sql_query")
        pipeline.connect("ans_router.continue", "memory_joiner")

        # Connect sql data to prompt
        pipeline.connect("sql_query.results", "ans_prompt_builder.sql_results")

        return pipeline



    def chat(self):
        while True:
            messages = [ChatMessage.from_system(SYSTEM_MESSAGE), ChatMessage.from_user(NEW_USER_MESSAGE_TEMPLATE)]
            query = input("Enter your question or 'q' to quit:")
            if query == "q":
                break
            result = self._pipeline.run(data=
            {
                "memory_retriever": {},
                "memory_joiner": {"values": [ChatMessage.from_user(query)]},
                "ans_prompt_builder": {
                    "template": messages,
                    "question": query,
                    "table_definition": TABLE_DEFINITION,
                },
                "memory_writer": {},
            },
                include_outputs_from=["ans_generator"]
            )
            if 'memory_joiner' in result:
                assistant_resp = result['memory_joiner']['messages'][-1]
                print(f"ðŸ¤– {assistant_resp.text}")
            else:
                assistant_resp = result['ans_generator']['replies'][0]
                print(f"ðŸ¤– {assistant_resp.text}")



    def gradio_chat(self, message, history):
        messages = [ChatMessage.from_system(SYSTEM_MESSAGE), ChatMessage.from_user(NEW_USER_MESSAGE_TEMPLATE)]
        for msg in history:
            if msg["role"] == "user":
                messages.append(ChatMessage.from_user(msg["content"]))
            elif msg["role"] == "assistant":
                messages.append(ChatMessage.from_assistant(msg["content"]))

        messages.append(ChatMessage.from_user(message))

        result = self._pipeline.run(data={
            "memory_retriever": {},
            "memory_joiner": {"values": [ChatMessage.from_user(message)]},
            "ans_prompt_builder": {
                "template": messages,  # or .prompt if required by your class
                "question": message,
                "table1": CARS_INFO,
                "table2": USED_CAR_FOR_SALE,
                "table3": CARS_HISTORY,
            },
            "memory_writer": {},
        }, include_outputs_from=["ans_generator"])

        # Get reply from the result structure (adjust as necessary for your codebase)
        if 'memory_joiner' in result:
            assistant_resp = result['memory_joiner']['messages'][-1]
        else:
            assistant_resp = result['ans_generator']['replies'][0]

        return assistant_resp.text