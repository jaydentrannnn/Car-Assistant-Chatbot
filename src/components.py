from typing import List
from haystack import component
import sqlite3
import pandas as pd
import os
from dotenv import load_dotenv, set_key
import requests

TEMPERATURE = 1
MAX_TOKENS = 4096



@component
class SQLQuery:
    def __init__(self, db_path: str):
        """
        Initializes the SQLQuery component with the path to the database.
        The connection is established in the run method.
        """
        self.db_path = db_path
        self.disallowed_keywords = {'DROP', 'DELETE', 'UPDATE', 'INSERT', 'ALTER'}

    @component.output_types(results=List[str], queries=List[str])
    def run(self, queries: List[str]) -> dict[str, any]:
        """
        Executes a list of SQL query strings.
        A new database connection is created for each run to ensure data freshness.
        """
        print("Running SQL Query...")
        results = []
        executed_queries = []
        queries = [queries[0].text.split('GENERATE_SQL:', 1)[-1].strip()]


        # Establish the connection inside the run method
        try:
            with sqlite3.connect(self.db_path) as connection:
                for query_block in queries:

                    cleaned_block = query_block.replace("```sql", "").replace("```", "").strip()
                    individual_queries = [q.strip() for q in cleaned_block.split(';') if q.strip()]

                    for query in individual_queries:
                        if any(keyword in query.upper().split() for keyword in self.disallowed_keywords):
                            print(f"Skipping disallowed query: {query}")
                            continue

                        if 'GENERATE_SQL:' in query:
                            query = query.replace('GENERATE_SQL:', '')
                        executed_queries.append(query)
                        try:
                            result_df = pd.read_sql_query(query, connection)
                            if not result_df.empty:
                                results.append(result_df.to_markdown(index=False))
                        except Exception as e:
                            print(f"Error executing query: '{query}'\nError: {e}")
                            results.append("")
        except sqlite3.Error as e:
            print(f"Database connection error: {e}")
            # If the connection fails, return empty results.
            return {"results": ['no_matching_result_found'], "queries": executed_queries}


        if len(results) == 0:
            results = ["No_matching_result_found"]

        return {"results": results, "queries": executed_queries}



def get_or_set_api_key():
    dotenv_path = '.env'
    load_dotenv(dotenv_path=dotenv_path)
    open_api_key = os.getenv("OPENAI_API_KEY")
    gemini_api_key = os.getenv("GEMINI_API_KEY")

    if not open_api_key:
        print("OpenAI API key not found.")
        openai_api_key = input("Please enter your OpenAI API key: ")
        set_key(dotenv_path, "OPENAI_API_KEY", open_api_key)
        print("API key saved to .env file for future use.")

    if not gemini_api_key:
        print("OpenAI API key not found.")
        gemini_api_key = input("Please enter your GEMINI API key: ")
        set_key(dotenv_path, "GEMINI_API_KEY", gemini_api_key)
        print("API key saved to .env file for future use.")



@component
class QwenChatGenerator:
    def __init__(self, api_url, model):
        self.api_url = api_url
        self.model = model

    @component.output_types(replies=list)
    def run(self, messages, **kwargs):
        payload = {
            "model": self.model,
            "messages": [{"role": m["role"], "content": m["content"]} for m in messages],
            "temperature": TEMPERATURE,
            "max_tokens": MAX_TOKENS
        }

        response = requests.post(self.api_url, json=payload)
        if response.status_code == 200:
            data = response.json()
            if "choices" in data and len(data["choices"]) > 0:
                return data["choices"][0]["message"]["content"]
            return data
        else:
            return f"Error {response.status_code}: {response.text}"