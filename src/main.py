from chatbot import ChatSearch
from memory_store import GLOBAL_CHAT_MEMORY
import gradio as gr

from config import THEME, TITLE, SHARE, OPENAI_CHAT_GENERATOR

def main(model):
    car_search = ChatSearch(llm_model=model, chat_memory=GLOBAL_CHAT_MEMORY)



    demo = gr.ChatInterface(
        fn= car_search.gradio_chat,
        type="messages",
        examples=[
            "What is the best performance sedan under $60000?",
            "What is a good family car to 6 under the budget of 50,000?"
        ],
        title=TITLE,
        theme=THEME
    )

    demo.launch(share=SHARE)


if __name__ == "__main__":
    main(OPENAI_CHAT_GENERATOR)
