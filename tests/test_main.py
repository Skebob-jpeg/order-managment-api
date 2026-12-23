
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import create_engine

from main import app
from database import get_session
from models import Base

test_engine = create_engine("sqlite:///test.db", connect_args={"check_same_thread": False})
Base.metadata.create_all(test_engine)
client = TestClient(app)

def get_override_session():
    with Session(test_engine) as session:
        yield session

app.dependency_overrides[get_session] = get_override_session

@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(test_engine)
    Base.metadata.create_all(test_engine)

@pytest.fixture()
def get_order_id():
    response = client.post("/order", json={"product": "Laptop", "quantity": 2})
    return response.json()["id"]

def test_about():
    response = client.get("/about")
    assert response.status_code == 200

def test_get_id(get_order_id):
    response = client.get(f"/order/{get_order_id}")
    data = response.json()
    assert response.status_code == 200
    assert data["id"] == get_order_id
    assert data["product"] == "Laptop"
    assert data["quantity"] == 2
    assert data["status"] == "pending"

def test_get_min_quantity(get_order_id):
    response = client.get(f"/order?min_quantity=2")
    data = response.json()

    assert response.status_code == 200
    check_data = None
    for d in data:
        if d["id"] == get_order_id:
            check_data = d["id"]
            break

    assert check_data == get_order_id

def test_get_product(get_order_id):
    response = client.get(f"/order?product=Lap")
    data = response.json()

    assert response.status_code == 200
    check_data = None
    for d in data:
        if d["id"] == get_order_id:
            check_data = d["product"]
            break

    assert check_data == "Laptop"

def test_get_product_and_quantity(get_order_id):
    response = client.get(f"/order?product=Lap&min_quantity=2")
    data = response.json()

    assert response.status_code == 200
    product = None
    quantity = None
    for d in data:
        if d["id"] == get_order_id:
            product = d["product"]
            quantity = d["quantity"]
            break

    assert product == "Laptop"
    assert quantity == 2

def test_get_limit(get_order_id):
    response = client.get(f"/order?limit=2")
    data = response.json()
    assert response.status_code == 200
    assert len(data) == 2

def test_get_offset(get_order_id):
    response = client.get(f"/order")
    data = response.json()
    assert response.status_code == 200

    response_check = client.get(f"/order?offset=2")
    data_check = response_check.json()

    assert response_check.status_code == 200
    assert data_check == data[2:]

def test_get_invalid_id(get_order_id):
    client.delete(f"/order/{get_order_id}")
    response = client.get(f"/order/{get_order_id}")
    data = response.json()

    assert response.status_code == 404
    assert "detail" in data
    assert data["detail"] == "Order not found"

def test_post():
    response = client.post("/order", json={"product": "Laptop", "quantity": 2})
    data = response.json()

    assert response.status_code == 201
    assert data["product"] == "Laptop"
    assert data["quantity"] == 2
    assert "id" in data
    assert data["status"] == "pending"

def test_post_invalid_product():
    response = client.post("/order", json={"product": "", "quantity": 2})
    data = response.json()

    assert response.status_code == 422

def test_post_none_product():
    response = client.post("/order", json={"quantity": 2})
    data = response.json()
    assert response.status_code == 422

def test_post_none_quantity():
    response = client.post("/order", json={"product": "Laptop"})
    data = response.json()

    assert response.status_code == 422

def test_post_invalid_quantity():
    response = client.post("/order", json={"product": "Laptop", "quantity": 0})
    data = response.json()

    assert response.status_code == 422

def test_post_product_max_length():
    response = client.post("/order", json={"product": "A" * 200, "quantity": 1})
    assert response.status_code == 201

def test_post_product_too_long():
    response = client.post("/order", json={"product": "A" * 201, "quantity": 2})
    assert response.status_code == 422

def test_put(get_order_id):
    response = client.put(f"/order/{get_order_id}", json={"product" : "Gaming PC", "quantity": 5,
                                                          "status": "processing"})
    data = response.json()

    assert response.status_code == 200
    assert "message" in data
    assert "id" in data

    response = client.get(f"/order/{get_order_id}")
    data = response.json()

    assert response.status_code == 200
    assert data["product"] == "Gaming PC"
    assert data["quantity"] == 5
    assert data["status"] == "processing"

def test_put_invalid_status_transition(get_order_id):
    response = client.put(f"/order/{get_order_id}", json={"product" : "Gaming PC", "quantity": 5,
                                                          "status": "shipped"})
    data = response.json()

    assert response.status_code == 400

    response = client.get(f"/order/{get_order_id}")
    data = response.json()

    assert response.status_code == 200
    assert data["product"] == "Laptop"
    assert data["quantity"] == 2
    assert data["status"] == "pending"

def test_put_invalid_product(get_order_id):
    response = client.put(f"/order/{get_order_id}", json={"product": "", "quantity": 2, "status" : "pending"})
    data = response.json()

    assert response.status_code == 422

def test_put_invalid_quantity(get_order_id):
    response = client.put(f"/order/{get_order_id}", json={"product": "Laptop", "quantity": 0,
                                                          "status": "pending"
                                                          })

    assert response.status_code == 422

def test_put_invalid_status(get_order_id):
    response = client.put(f"/order/{get_order_id}", json={"product": "Laptop", "quantity": 2,
                                                          "status" : "test"})

    assert response.status_code == 422

def test_put_invalid_id(get_order_id):
    client.delete(f"/order/{get_order_id}")
    response = client.put(f"/order/{get_order_id}", json={"product": "Laptop", "quantity": 2,
                                                          "status" : "pending"})
    data = response.json()

    assert response.status_code == 404
    assert "detail" in data
    assert data["detail"] == "Order not found"

def test_patch_one_field(get_order_id):
    response = client.patch(f"/order/{get_order_id}", json={"status": "processing"})
    data = response.json()

    assert response.status_code == 200
    assert "message" in data
    assert "id" in data

    response = client.get(f"/order/{get_order_id}")
    data = response.json()

    assert response.status_code == 200
    assert "quantity" in data
    assert data["quantity"] == 2
    assert "product" in data
    assert data["product"] == "Laptop"
    assert "status" in data
    assert data["status"] == "processing"

def test_patch_multiple_fields(get_order_id):
    response = client.patch(f"/order/{get_order_id}", json={"product" : "Gaming PC", "quantity": 5})
    data = response.json()

    assert response.status_code == 200
    assert "message" in data
    assert "id" in data

    response = client.get(f"/order/{get_order_id}")
    data = response.json()

    assert response.status_code == 200
    assert "quantity" in data
    assert data["quantity"] == 5
    assert "product" in data
    assert data["product"] == "Gaming PC"
    assert "status" in data
    assert data["status"] == "pending"

def test_patch_multiple_fields_invalid(get_order_id):
    response = client.patch(f"/order/{get_order_id}", json={"product" : "Gaming PC", "quantity": 5,
                                                            "status" : "shipped"})
    assert response.status_code == 400
    response = client.get(f"/order/{get_order_id}")
    data = response.json()
    assert data["product"] == "Laptop"
    assert data["quantity"] == 2
    assert data["status"] == "pending"


def test_patch_empty_body(get_order_id):
    response = client.patch(f"/order/{get_order_id}", json={})
    data = response.json()

    assert response.status_code == 400
    assert "detail" in data
    assert data["detail"] == "Bad request"

def test_patch_invalid_status_transition(get_order_id):
    response = client.patch(f"/order/{get_order_id}", json={"status" : "shipped"})
    data = response.json()

    assert response.status_code == 400

    response = client.get(f"/order/{get_order_id}")
    data = response.json()

    assert response.status_code == 200
    assert data["product"] == "Laptop"
    assert data["quantity"] == 2
    assert data["status"] == "pending"

def test_patch_invalid_id(get_order_id):
    client.delete(f"/order/{get_order_id}")

    response = client.patch(f"/order/{get_order_id}", json={"status" : "processing"})
    data = response.json()

    assert response.status_code == 404
    assert "detail" in data
    assert data["detail"] == "Order not found"

def test_patch_invalid_quantity(get_order_id):
    response = client.patch(f"/order/{get_order_id}", json={"quantity": 0})
    assert response.status_code == 422

    response = client.get(f"/order/{get_order_id}")
    data = response.json()
    assert "quantity" in data
    assert data["quantity"] == 2


def test_delete(get_order_id):
    response = client.delete(f"/order/{get_order_id}")
    data = response.json()

    assert response.status_code == 200
    assert "message" in data
    assert "id" in data
    assert data["message"] == "Order deleted"
    assert data["id"] == get_order_id

def test_delete_invalid_id(get_order_id):
    client.delete(f"/order/{get_order_id}")
    response = client.delete(f"/order/{get_order_id}")
    data = response.json()

    assert response.status_code == 404
    assert "detail" in data
    assert data["detail"] == "Order not found"

app.dependency_overrides.pop(get_session, None)