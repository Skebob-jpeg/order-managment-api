\# Order Management API



A REST API for managing orders, featuring user authentication, role-based access control, and order status change history.



Features



\- User registration and login

\- JWT-based authentication

\- Role-based access control (User, Admin, Owner)

\- Create and manage orders

\- Update order statuses

\- Administrative endpoints for managing users and orders

\- Order status change history



Technologies



\- Python

\- FastAPI

\- PostgreSQL

\- SQLAlchemy

\- Alembic

\- Docker

\- Pytest



Project Structure



Order Management API/

|-- migrations/

|   |-- versions/

|   |-- env.py

|   |-- README

|   |-- script.py.mako

|

|-- tests/

|   |-- test\_main.py

|

|-- admin.py

|-- alembic.ini

|-- database.py

|-- main.py

|-- models.py

|-- order\_history.py

|-- orders.py

|-- secret.py

|-- users.py

|-- requirements.txt

|-- .gitignore

|-- README.md



Requirements



\- Python 3.14

\- Docker

\- PostgreSQL

\- Dependencies listed in requirements.txt



Installation



Clone the repository:



git clone https://github.com/Skebob-jpeg/order-managment-api.git

cd order-managment-api



Create a virtual environment:



python -m venv .venv



Install dependencies:



pip install -r requirements.txt



Configuration



Configure the following variables in secret.py:



ALGORITHM = "HS256"

SECRET\_KEY = "<your JWT key>"

DATABASE\_PASSWORD = "<your database password>"



Do not publish your actual secret key or database password.



Running the Project



Start the PostgreSQL container using Docker:



docker compose up -d



Start the FastAPI development server:



fastapi dev main.py



API Documentation



After starting the server, interactive API documentation is available at:



\- Swagger UI: http://127.0.0.1:8000/docs

\- ReDoc: http://127.0.0.1:8000/redoc



Running Tests



Run the test suite:



python -m pytest tests/test\_main.py



Author



\- Name: Oliinyk Bohdan

\- GitHub: https://github.com/Skebob-jpeg

