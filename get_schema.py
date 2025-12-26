import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

db_connection_string = os.getenv("DB_CONNECTION_STRING")
DB_SCHEMA = os.getenv("DB_SCHEMA", "crawford")
LINE_TABLE = os.getenv('LINE_TABLE', 'line_data')

if not db_connection_string:
    print("DB_CONNECTION_STRING environment variable not set.")
else:
    try:
        conn = psycopg2.connect(db_connection_string)
        cur = conn.cursor()
        cur.execute("""
            SELECT column_name, data_type, udt_name
            FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s;
        """, (DB_SCHEMA, LINE_TABLE))
        columns = cur.fetchall()
        for col in columns:
            print(f"Column: {col[0]}, Type: {col[1]}, UDT Name: {col[2]}")
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error connecting to database or querying schema: {e}")