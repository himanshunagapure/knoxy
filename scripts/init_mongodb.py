
from app.core.mongodb import (
    ping_mongodb,
    create_mongodb_indexes,
    close_mongodb,
)


def initialize_mongodb():
    try:
        # Verify MongoDB connection
        result = ping_mongodb()
        print("MongoDB connected:", result)

        # Create collections and indexes
        create_mongodb_indexes()

    finally:
        close_mongodb()


if __name__ == "__main__":
    initialize_mongodb()
