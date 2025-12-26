
import random
import time
import os
from datetime import datetime
from sqlalchemy import create_engine, text
import names
from dotenv import load_dotenv

load_dotenv()

# --- PostgreSQL Connection ---
db_connection_string = os.getenv("DB_CONNECTION_STRING")
DB_SCHEMA = os.getenv("DB_SCHEMA", "Project_one") # Default to Project_one if not set
if not db_connection_string:
    raise ValueError("DB_CONNECTION_STRING environment variable not set.")
engine = create_engine(db_connection_string)

# --- Sample Data ---
feature_types = ['Building', 'Building Under Construction', 'Road', 'River', 'Powerline', 'Water Pipeline']
project_numbers = [f'P-{random.randint(100, 999)}' for _ in range(5)]
tables = [
    os.getenv('POINT_TABLE', 'point_data'),
    os.getenv('LINE_TABLE', 'line_data'),
    os.getenv('POLYGON_TABLE', 'polygon')
]

print("Mapping data simulator started... Press Ctrl+C to stop.")

# --- Set schema for new connections ---
# This ensures that the tables are created in the correct schema.
# with engine.connect() as conn:
#     conn.execute(text(f'SET search_path TO "{DB_SCHEMA}";'))

while True:
    try:
        table_to_insert = random.choice(tables)
        with engine.connect() as conn:
            # Use schema-qualified table name
            table_name = f'"{DB_SCHEMA}"."{table_to_insert}"'
            
            created_by = names.get_full_name()
            feature_type = random.choice(feature_types)
            project_number = random.choice(project_numbers)
            now = datetime.now()

            # Using parameterized queries to prevent SQL injection
            insert_query = text(f"""
                INSERT INTO {table_name} (project_number, created_by, created_at, modified_by, modified_at, feature_type)
                VALUES (:project_number, :created_by, :created_at, :modified_by, :modified_at, :feature_type);
            """)

            conn.execute(insert_query, {
                "project_number": project_number,
                "created_by": created_by,
                "created_at": now,
                "modified_by": created_by,
                "modified_at": now,
                "feature_type": feature_type
            })
            print(f"Inserted into {table_name}: {project_number}, {feature_type} by {created_by}")
            
            # Commit the transaction
            conn.commit()

    except Exception as e:
        print(f"An error occurred: {e}")

    time.sleep(10)  # Wait 10 seconds before next insert
