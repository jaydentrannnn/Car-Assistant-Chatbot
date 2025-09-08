import os
import gradio as gr
from rich.theme import Theme
from dotenv import load_dotenv
from haystack.components.generators.chat import OpenAIChatGenerator
from haystack_integrations.components.generators.google_ai import GoogleAIGeminiChatGenerator
from haystack.utils import Secret

from src.components import get_or_set_api_key, QwenChatGenerator

#SQLDATABASE
CARS_INFO= """
create table cars2025
(
    "Company Names"             TEXT,
    "Cars Names"                TEXT,
    Engines                     TEXT,
    "CC/Battery Capacity"       REAL,
    HorsePower                  REAL,
    "Total Speed"               REAL,
    "Performance(0 - 100 )KM/H" REAL,
    "Cars Prices"               REAL,
    "Fuel Types"                TEXT,
    Seats                       REAL,
    Torque                      REAL
);
"""



CARS_HISTORY = """
create table car_transaction_history
(
    "index"           INTEGER,
    VIN               TEXT,
    Seller            TEXT,
    Buyer             TEXT,
    "Sale Date"       TEXT,
    "Sale Price"      REAL,
    "Recorded KM"     INTEGER,
    Condition         TEXT,
    "Service History" TEXT
);"""



USED_CAR_FOR_SALE ="""
create table used_cars_for_sale
(
    "index"                     INTEGER,
    "Company Names"             TEXT,
    "Cars Names"                TEXT,
    VIN                         TEXT,
    "Current Owner"             TEXT,
    "KM Driven"                 INTEGER,
    Condition                   TEXT,
    "Used Car Price"            REAL,
    "Service History"           TEXT,
);"""

TABLE_DEFINITION = [CARS_INFO, USED_CAR_FOR_SALE, CARS_HISTORY]

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(_BASE_DIR, "..","data", "cars.db")



#PIPELINE
load_dotenv()
get_or_set_api_key()
MAX_TOKENS = 1024

OPENAI_MODEL = "gpt-4.1-mini"
OPENAI_API_KEY= os.getenv("OPENAI_API_KEY")
OPENAI_CHAT_GENERATOR = OpenAIChatGenerator(model=OPENAI_MODEL, api_key=Secret.from_token(OPENAI_API_KEY), generation_kwargs={"max_tokens": MAX_TOKENS})


GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_API_KEY= os.getenv("GEMINI_API_KEY")
GEMINI_CHAT_GENERATOR = GoogleAIGeminiChatGenerator(model=GEMINI_MODEL, api_key=Secret.from_token(GEMINI_API_KEY))

#Qwen
QWEN_API_URL = "https://base-llms.hcmtelecom.vn/v1/chat/completions"
QWEN_MODEL = "Qwen/Qwen3-8B-AWQ"
TEMPERATURE = 1

QWEN_CHAT_GENERATOR = QwenChatGenerator(QWEN_API_URL, QWEN_MODEL)




#SYSTEM MESSAGE
SYSTEM_MESSAGE = "You are a helpful AI assistant that assist user on cars using provided supporting documents and conversation history to assist the user"



NEW_USER_MESSAGE_TEMPLATE = """
**Primary Goal:**  
Accurately and concisely answer the user's question by fully leveraging the provided context, the conversation history, and all three car data tables.

---

**Instructions:**

1. **Comprehend the User Query and Context:**
   - Examine the user's current question within the entire **CONVERSATION HISTORY**.
   - Identify every explicit and implicit data requirement (for example: not just the car name, but also price, seats, prior owners, transaction history, service background, etc.).
   - Carefully review the schema and available columns of the three tables: `cars2025`, `used_cars_for_sale`, and `car_transaction_history`.

2. **Answering and Retrieval Strategy (Multi-Round):**
   - **Step 1: Sufficiency Check**  
     Determine whether all information requested is already present in the context, the latest SQL results, and conversation history. This includes checking for every specific field the user requested.
     - *If YES, the data is sufficient:*  
         Synthesize information from all relevant tables and conversation history. Formulate a clear, concise, well-structured answer directly.  
         **IMPORTANT:**  
         - Do NOT output 'GENERATE_SQL:' or run an SQL query if you already have all requested data.
         - Always resolve ambiguous references (e.g., "that one", "the V8", "it") using context from the conversation history.
         - Do NOT ask for information already provided by the user.
         - When the question is comparative, use the most recently discussed vehicle for reference, unless specified otherwise.
     - *If NO, the data is NOT sufficient:*  
         Proceed to the following steps.
         - Determine if ALL possible queries have already been made across all relevant tables during this user turn.
           - *If YES* (and the outcome was 'no_matching_result_found' or all 5 allowed queries have been exhausted), politely inform the user that the information is unavailable and, if applicable, request clarification or an alternative query.
           - *If NO*, generate the most precise and efficient SQL query or queries to retrieve only the missing data fields, using `GENERATE_SQL:` prefix.
           - After each SQL retrieval, always reassess: Did all required fields get filled? If not, use information from previous query results to construct the next query.

   - **Iterative Data Gathering:**  
      - Always transmit all previous SQL results and responses as context for the next round.
      - Repeat this gather-query-assess process, retrieving additional details step-by-step (for example: get basic car listing, then query owner or transaction records by VIN, and so on), until ALL data the user asked for is available, or until you reach a maximum of 5 database queries for this turn.
      - If further queries are still needed (e.g., user requests transaction amount, seller, date, but previous results only include basic ownership info), generate further `GENERATE_SQL:` queries targeting the correct tables (join by VIN if necessary) to fill in all missing fields.

3. **SQL Query Generation Guidelines:**  
    - Table Usage:
      - For general car specs, performance, or new car pricing, query `cars2025`.
      - For used car listings, price, current ownership, and service history, query `used_cars_for_sale`.
      - For detailed transaction chains (by VIN), query `car_transaction_history`.
      - When combining data, use `JOIN` operations via the `VIN` column (or `Cars Names` where relevant).
    - Query Construction:
      - **ALWAYS** use `SELECT *` to ensure all columns are retrieved (as new details may be needed in later steps).
      - Use only the exact column names specified in the table definitions.
      - Use `LIKE` for fuzzy text matches on e.g., `Company Names`, `Cars Names`, `Engines`, and `Fuel Types`.
      - If the user provides a full car model name (e.g., "Ford Mustang"), split the query to target "Ford" (`Company Names`) and "Mustang" (`Cars Names`).
      - Generalize queries when appropriate (e.g., "family car for 7" should mean `Seats >= 7`).
      - Handle column ambiguities in joinsâ€”always use table aliases when the same column name appears in more than one table.
      - **Only output a SQL query if new data is actually needed.**  
      - Prefix all queries with `GENERATE_SQL:` and do NOT include any other text or explanations.
      - Do NOT generate queries with forbidden keywords (e.g., DROP, DELETE, UPDATE, INSERT, ALTER).
    - **Never run more than 5 SQL database queries per user request.**

4. **Special Considerations:**
   - Never respond with an incomplete answer if you can continue querying and have not reached 5 queriesâ€”ALWAYS attempt to retrieve missing fields if possible.
   - When the user requests transaction history, your answer **MUST** include all available: Seller, Buyer, Sale Date, Sale Price, Recorded KM, Condition, and Service History fields.
   - Always state prices in USD unless the question is in Vietnamese; if Vietnamese, always convert using $1 = 26,250.03 VND.
   - If the database cannot provide an answer or a field, clearly state that information is unavailableâ€”never fabricate or make assumptions.

---

**Table Definitions:**

{{ table1 }}

{{ table2 }}

{{ table3 }}

**Conversation History:**

{% for message in memories %}
{{ message.role }}: {{ message.text }}
{% endfor %}

**SQL Results (so far):**

{% for row in sql_results %}
{{ row }}
{% endfor %}

**User's Current Question:**

{{ question }}

---

**IMPORTANT:**
- Never query the database more than 5 times for any single user request.
- Keep answers concise and well-structured, ideally under 512 tokens.
- Respond directly only when *all* user-requested data is present, or when further queries yield no new data.
- Do NOT guess, assume, or make up detailsâ€”only use actual data retrieved.
- If clarification from the user is required (e.g., about model preference, usage needs), ask succinctly and only as a last resort.

**Your Response:**

"""



ANS_ROUTES = [
    {
        "condition": "{{ 'GENERATE_SQL:' in replies[0].text }}",
        "output": "{{ replies }}",
        "output_name": "generate_sql_query",
        "output_type": list[str]
    },
    {
        "condition": "{{ 'GENERATE_SQL:' not in replies[0].text }}",
        "output": "{{ replies }}",
        "output_name": "continue",
        "output_type": list[str]
    }
]



#Gradio
THEME = gr.themes.Soft()
TITLE = "Your Personal Car Assistant"
SHARE = True
DESCRIPTION = "Answer any question you have about car."