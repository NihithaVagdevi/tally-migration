import mariadb

def _get_connection():
    try:
        conn = mariadb.connect(
            user="root",
            password="mariadb-pw",
            host="localhost",
            port=3306,
            database="address_book"
        )

        return conn
    except mariadb.Error as e:
        print(f"Error connecting to MariaDB Platform: {e}")
        raise e


def get_cursor(dictionary = True):
    conn = _get_connection()
    cursor = conn.cursor()
    return cursor


def close_cursor(cursor):
    cursor.close()
    cursor.connection.close()
