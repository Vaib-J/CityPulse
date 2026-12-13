import os
import mysql.connector
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()


def get_db_connection():
    """
    Establish and return a connection to MySQL.
    """

    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", 3306)),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )

    return connection
