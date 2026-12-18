from database.database import engine


def test_database_connection():
    with engine.connect() as connection:
        assert connection is not None
