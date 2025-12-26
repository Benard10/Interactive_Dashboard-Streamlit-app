import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError
from dotenv import load_dotenv

load_dotenv()

def get_engine():
    """
    Creates and returns a SQLAlchemy engine.
    Returns None if the connection string is not set.
    """
    connection_string = os.environ.get("DB_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("DB_CONNECTION_STRING environment variable not set.")
    return create_engine(
        connection_string,
        connect_args={'options': '-csearch_path=crawford,public'}
    )

def get_session(engine):
    """
    Creates and returns a new SQLAlchemy session.
    """
    Session = sessionmaker(bind=engine)
    return Session()

def test_connection(engine):
    """
    Tests the database connection and returns a tuple of (bool, str).
    """
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1"))
            if result.scalar() == 1:
                return True, "Database connection successful."
    except SQLAlchemyError as e:
        return False, f"Database connection failed: {e}"
    return False, "Database connection failed for an unknown reason."