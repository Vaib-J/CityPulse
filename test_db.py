
from src.database.connection import get_db_connection


try:
    connection = get_db_connection()

    if connection.is_connected():
        print("Successfully connected to MySQL!")

        cursor = connection.cursor()

        cursor.execute("SELECT DATABASE();")
        result = cursor.fetchone()

        print("Connected database:", result[0])

        cursor.close()
        connection.close()

        print("Database connection closed.")

except Exception as error:
    print("Database connection failed:", error)
  