from sqlalchemy import text
from database import get_engine
import os
from dotenv import load_dotenv

load_dotenv()

def add_indexes():
    """
    Adds indexes to the database tables to improve query performance.
    """
    engine = get_engine()
    DB_SCHEMA = os.getenv("DB_SCHEMA", "public")
    POINT_TABLE = os.getenv('POINT_TABLE', 'point_data')
    LINE_TABLE = os.getenv('LINE_TABLE', 'line_data')
    POLYGON_TABLE = os.getenv('POLYGON_TABLE', 'polygon')
    
    index_queries = [
        # Indexes on feature_type
        f"CREATE INDEX IF NOT EXISTS idx_{POINT_TABLE}_feature_type ON {DB_SCHEMA}.{POINT_TABLE} (feature_type);",
        f"CREATE INDEX IF NOT EXISTS idx_{LINE_TABLE}_feature_type ON {DB_SCHEMA}.{LINE_TABLE} (feature_type);",
        f"CREATE INDEX IF NOT EXISTS idx_{POLYGON_TABLE}_feature_type ON {DB_SCHEMA}.{POLYGON_TABLE} (feature_type);",

        # Indexes on created_at
        f"CREATE INDEX IF NOT EXISTS idx_{POINT_TABLE}_created_at ON {DB_SCHEMA}.{POINT_TABLE} (created_at);",
        f"CREATE INDEX IF NOT EXISTS idx_{LINE_TABLE}_created_at ON {DB_SCHEMA}.{LINE_TABLE} (created_at);",
        f"CREATE INDEX IF NOT EXISTS idx_{POLYGON_TABLE}_created_at ON {DB_SCHEMA}.{POLYGON_TABLE} (created_at);",

        # Spatial indexes on geom
        f"CREATE INDEX IF NOT EXISTS idx_{POINT_TABLE}_geom ON {DB_SCHEMA}.{POINT_TABLE} USING GIST (geom);",
        f"CREATE INDEX IF NOT EXISTS idx_{LINE_TABLE}_geom ON {DB_SCHEMA}.{LINE_TABLE} USING GIST (geom);",
        f"CREATE INDEX IF NOT EXISTS idx_{POLYGON_TABLE}_geom ON {DB_SCHEMA}.{POLYGON_TABLE} USING GIST (geom);"
    ]

    try:
        with engine.connect() as connection:
            with connection.begin() as trans:
                print("Creating indexes...")
                for query in index_queries:
                    connection.execute(text(query))
                    print(f"Executed: {query}")
                trans.commit()
            print("Successfully created all indexes!")
    except Exception as e:
        print(f"An error occurred while creating indexes: {e}")

if __name__ == '__main__':
    add_indexes()