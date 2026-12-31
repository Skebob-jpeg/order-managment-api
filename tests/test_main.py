import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import create_engine

from main import app
from database import get_session
from models import Base, UserModel, Roles


test_engine = create_engine(
    "sqlite:///test.db",
    connect_args={"check_same_thread": False}
)

Base.metadata.create_all(test_engine)
client = TestClient(app)


def get_override_session():
    with Session(test_engine) as session:
        yield session


app.dependency_overrides[get_session] = get_override_session


@pytest.fixture(autouse=True)
def clean_database():
    with test_engine.begin() as connection:
        Base.metadata.drop_all(connection)
        Base.metadata.create_all(connection)

    with Session(test_engine) as session:
        print(session.query(UserModel).all())

@pytest.fixture()
def get_user_token():
    client.post("/register", json={
        "email": "test@gmail.com",
        "password": "12345"
    })

    response = client.post("/login", json={
        "email": "test@gmail.com",
        "password": "12345"
    })

    return response.json()["access_token"]


# Заголовки авторизації звичайного користувача
@pytest.fixture()
def auth_headers(get_user_token):
    return {
        "Authorization": f"Bearer {get_user_token}"
    }


@pytest.fixture()
def get_admin_token():
    client.post("/register", json={
        "email": "admin@gmail.com",
        "password": "12345"
    })

    with Session(test_engine) as session:
        user = session.query(UserModel).filter_by(
            email="admin@gmail.com"
        ).first()

        user.role = Roles.admin
        session.commit()

    response = client.post("/login", json={
        "email": "admin@gmail.com",
        "password": "12345"
    })

    return response.json()["access_token"]


@pytest.fixture()
def admin_headers(get_admin_token):
    return {
        "Authorization": f"Bearer {get_admin_token}"
    }


# Створюємо замовлення
@pytest.fixture()
def get_order_id(auth_headers):
    response = client.post(
        "/order",
        json={"product": "Laptop", "quantity": 2},
        headers=auth_headers
    )

    return response.json()["id"]


def test_about():
    response = client.get("/about")
    assert response.status_code == 200


def test_register():
    response = client.post("/register", json={
        "email": "new@gmail.com",
        "password": "12345"
    })

    assert response.status_code == 201


def test_register_duplicate():
    client.post("/register", json={
        "email": "test@gmail.com",
        "password": "12345"
    })

    response = client.post("/register", json={
        "email": "test@gmail.com",
        "password": "12345"
    })

    assert response.status_code == 409


def test_login():
    client.post("/register", json={
        "email": "test@gmail.com",
        "password": "12345"
    })

    response = client.post("/login", json={
        "email": "test@gmail.com",
        "password": "12345"
    })

    assert response.status_code == 200
    assert "access_token" in response.json()


def test_login_invalid_password():
    client.post("/register", json={
        "email": "test@gmail.com",
        "password": "12345"
    })

    response = client.post("/login", json={
        "email": "test@gmail.com",
        "password": "wrongpassword"
    })

    assert response.status_code == 401


def test_get_me(auth_headers):
    response = client.get("/me", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["email"] == "test@gmail.com"


def test_get_me_without_token():
    response = client.get("/me")

    assert response.status_code == 401


def test_get_me_invalid_token():
    response = client.get(
        "/me",
        headers={"Authorization": "Bearer invalid_token"}
    )

    assert response.status_code == 401


def test_get_id(get_order_id, auth_headers):
    response = client.get(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 200
    assert data["id"] == get_order_id
    assert data["product"] == "Laptop"
    assert data["quantity"] == 2
    assert data["status"] == "pending"


def test_get_min_quantity(get_order_id, auth_headers):
    response = client.get(
        "/order?min_quantity=2",
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 200
    assert any(d["id"] == get_order_id for d in data)


def test_get_product(get_order_id, auth_headers):
    response = client.get(
        "/order?product=Lap",
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 200
    assert any(d["product"] == "Laptop" for d in data)


def test_get_product_and_quantity(get_order_id, auth_headers):
    response = client.get(
        "/order?product=Lap&min_quantity=2",
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 200
    assert any(
        d["product"] == "Laptop" and d["quantity"] == 2
        for d in data
    )


def test_get_limit(get_order_id, auth_headers):
    response = client.get(
        "/order?limit=2",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_get_offset(get_order_id, auth_headers):
    response = client.get("/order", headers=auth_headers)
    data = response.json()

    response_check = client.get(
        "/order?offset=2",
        headers=auth_headers
    )

    data_check = response_check.json()

    assert response.status_code == 200
    assert response_check.status_code == 200
    assert data_check == data[2:]


def test_get_invalid_id(get_order_id, auth_headers):
    client.delete(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    response = client.get(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


def test_post(auth_headers):
    response = client.post(
        "/order",
        json={"product": "Laptop", "quantity": 2},
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 201
    assert data["product"] == "Laptop"
    assert data["quantity"] == 2
    assert "id" in data
    assert data["status"] == "pending"


def test_post_without_token():
    response = client.post(
        "/order",
        json={"product": "Laptop", "quantity": 2}
    )

    assert response.status_code == 401


def test_post_invalid_product(auth_headers):
    response = client.post(
        "/order",
        json={"product": "", "quantity": 2},
        headers=auth_headers
    )

    assert response.status_code == 422


def test_post_none_product(auth_headers):
    response = client.post(
        "/order",
        json={"quantity": 2},
        headers=auth_headers
    )

    assert response.status_code == 422


def test_post_none_quantity(auth_headers):
    response = client.post(
        "/order",
        json={"product": "Laptop"},
        headers=auth_headers
    )

    assert response.status_code == 422


def test_post_invalid_quantity(auth_headers):
    response = client.post(
        "/order",
        json={"product": "Laptop", "quantity": 0},
        headers=auth_headers
    )

    assert response.status_code == 422


def test_post_product_max_length(auth_headers):
    response = client.post(
        "/order",
        json={"product": "A" * 200, "quantity": 1},
        headers=auth_headers
    )

    assert response.status_code == 201


def test_post_product_too_long(auth_headers):
    response = client.post(
        "/order",
        json={"product": "A" * 201, "quantity": 2},
        headers=auth_headers
    )

    assert response.status_code == 422


def test_put(get_order_id, auth_headers):
    response = client.put(
        f"/order/{get_order_id}",
        json={
            "product": "Gaming PC",
            "quantity": 5,
            "status": "processing"
        },
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 200
    assert "message" in data
    assert "id" in data

    response = client.get(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 200
    assert data["product"] == "Gaming PC"
    assert data["quantity"] == 5
    assert data["status"] == "processing"


def test_put_invalid_status_transition(get_order_id, auth_headers):
    response = client.put(
        f"/order/{get_order_id}",
        json={
            "product": "Gaming PC",
            "quantity": 5,
            "status": "shipped"
        },
        headers=auth_headers
    )

    assert response.status_code == 400

    response = client.get(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 200
    assert data["product"] == "Laptop"
    assert data["quantity"] == 2
    assert data["status"] == "pending"


def test_put_invalid_product(get_order_id, auth_headers):
    response = client.put(
        f"/order/{get_order_id}",
        json={
            "product": "",
            "quantity": 2,
            "status": "pending"
        },
        headers=auth_headers
    )

    assert response.status_code == 422


def test_put_invalid_quantity(get_order_id, auth_headers):
    response = client.put(
        f"/order/{get_order_id}",
        json={
            "product": "Laptop",
            "quantity": 0,
            "status": "pending"
        },
        headers=auth_headers
    )

    assert response.status_code == 422


def test_put_invalid_status(get_order_id, auth_headers):
    response = client.put(
        f"/order/{get_order_id}",
        json={
            "product": "Laptop",
            "quantity": 2,
            "status": "test"
        },
        headers=auth_headers
    )

    assert response.status_code == 422


def test_put_invalid_id(get_order_id, auth_headers):
    client.delete(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    response = client.put(
        f"/order/{get_order_id}",
        json={
            "product": "Laptop",
            "quantity": 2,
            "status": "pending"
        },
        headers=auth_headers
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


def test_patch_one_field(get_order_id, auth_headers):
    response = client.patch(
        f"/order/{get_order_id}",
        json={"status": "processing"},
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 200
    assert "message" in data
    assert "id" in data

    response = client.get(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 200
    assert data["quantity"] == 2
    assert data["product"] == "Laptop"
    assert data["status"] == "processing"


def test_patch_multiple_fields(get_order_id, auth_headers):
    response = client.patch(
        f"/order/{get_order_id}",
        json={"product": "Gaming PC", "quantity": 5},
        headers=auth_headers
    )

    assert response.status_code == 200

    response = client.get(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 200
    assert data["quantity"] == 5
    assert data["product"] == "Gaming PC"
    assert data["status"] == "pending"


def test_patch_multiple_fields_invalid(get_order_id, auth_headers):
    response = client.patch(
        f"/order/{get_order_id}",
        json={
            "product": "Gaming PC",
            "quantity": 5,
            "status": "shipped"
        },
        headers=auth_headers
    )

    assert response.status_code == 400

    response = client.get(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    data = response.json()

    assert data["product"] == "Laptop"
    assert data["quantity"] == 2
    assert data["status"] == "pending"


def test_patch_empty_body(get_order_id, auth_headers):
    response = client.patch(
        f"/order/{get_order_id}",
        json={},
        headers=auth_headers
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Bad request"


def test_patch_invalid_status_transition(get_order_id, auth_headers):
    response = client.patch(
        f"/order/{get_order_id}",
        json={"status": "shipped"},
        headers=auth_headers
    )

    assert response.status_code == 400

    response = client.get(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 200
    assert data["product"] == "Laptop"
    assert data["quantity"] == 2
    assert data["status"] == "pending"


def test_patch_invalid_id(get_order_id, auth_headers):
    client.delete(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    response = client.patch(
        f"/order/{get_order_id}",
        json={"status": "processing"},
        headers=auth_headers
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


def test_patch_invalid_quantity(get_order_id, auth_headers):
    response = client.patch(
        f"/order/{get_order_id}",
        json={"quantity": 0},
        headers=auth_headers
    )

    assert response.status_code == 422

    response = client.get(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    assert response.json()["quantity"] == 2

def test_delete(get_order_id, auth_headers):
    response = client.delete(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    data = response.json()

    assert response.status_code == 200
    assert data["message"] == "Order deleted"
    assert data["id"] == get_order_id


def test_delete_invalid_id(get_order_id, auth_headers):
    client.delete(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    response = client.delete(
        f"/order/{get_order_id}",
        headers=auth_headers
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"

def test_admin_access(admin_headers):
    response = client.get(
        "/admin/user",
        headers=admin_headers
    )

    assert response.status_code == 200


def test_user_forbidden_from_admin(auth_headers):
    response = client.get(
        "/admin/user",
        headers=auth_headers
    )

    assert response.status_code == 403

@pytest.fixture()
def get_owner_token():
    client.post("/register", json={
        "email": "owner@gmail.com",
        "password": "12345"
    })

    with Session(test_engine) as session:
        user = session.query(UserModel).filter_by(
            email="owner@gmail.com"
        ).first()

        user.role = Roles.owner
        session.commit()

    response = client.post("/login", json={
        "email": "owner@gmail.com",
        "password": "12345"
    })

    return response.json()["access_token"]


@pytest.fixture()
def owner_headers(get_owner_token):
    return {
        "Authorization": f"Bearer {get_owner_token}"
    }

def test_get_user(admin_headers):
    client.post("/register", json={
        "email": "user2@gmail.com",
        "password": "12345"
    })

    with Session(test_engine) as session:
        user = session.query(UserModel).filter_by(
            email="user2@gmail.com"
        ).first()
        user_id = user.id

    response = client.get(
        f"/admin/user/{user_id}",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["email"] == "user2@gmail.com"


def test_get_user_invalid_id(admin_headers):
    response = client.get(
        "/admin/user/999",
        headers=admin_headers
    )

    assert response.status_code == 404


def test_get_user_orders(admin_headers, get_order_id):
    with Session(test_engine) as session:
        user = session.query(UserModel).filter_by(
            email="test@gmail.com"
        ).first()
        user_id = user.id

    response = client.get(
        f"/admin/user/{user_id}/orders",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()[0]["id"] == get_order_id


def test_get_user_history(admin_headers, auth_headers):
    with Session(test_engine) as session:
        user = session.query(UserModel).filter_by(
            email="test@gmail.com"
        ).first()
        user_id = user.id

    response = client.get(
        f"/admin/user/{user_id}/history",
        headers=admin_headers
    )

    assert response.status_code == 200


def test_update_user_role(owner_headers):
    client.post("/register", json={
        "email": "user2@gmail.com",
        "password": "12345"
    })

    with Session(test_engine) as session:
        user = session.query(UserModel).filter_by(
            email="user2@gmail.com"
        ).first()
        user_id = user.id

    response = client.patch(
        f"/admin/user/{user_id}/role",
        json={"role": "admin"},
        headers=owner_headers
    )

    assert response.status_code == 200


def test_update_user_role_by_admin(admin_headers):
    client.post("/register", json={
        "email": "user2@gmail.com",
        "password": "12345"
    })

    with Session(test_engine) as session:
        user = session.query(UserModel).filter_by(
            email="user2@gmail.com"
        ).first()
        user_id = user.id

    response = client.patch(
        f"/admin/user/{user_id}/role",
        json={"role": "admin"},
        headers=admin_headers
    )

    assert response.status_code == 403


def test_update_own_role(owner_headers):
    with Session(test_engine) as session:
        user = session.query(UserModel).filter_by(
            email="owner@gmail.com"
        ).first()
        user_id = user.id

    response = client.patch(
        f"/admin/user/{user_id}/role",
        json={"role": "user"},
        headers=owner_headers
    )

    assert response.status_code == 409


def test_update_role_invalid_user(owner_headers):
    response = client.patch(
        "/admin/user/999/role",
        json={"role": "admin"},
        headers=owner_headers
    )

    assert response.status_code == 404


def test_get_all_orders(admin_headers, get_order_id):
    response = client.get(
        "/admin/order",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()[0]["id"] == get_order_id


def test_get_order(admin_headers, get_order_id):
    response = client.get(
        f"/admin/order/{get_order_id}",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["id"] == get_order_id


def test_get_order_invalid_id(admin_headers):
    response = client.get(
        "/admin/order/999",
        headers=admin_headers
    )

    assert response.status_code == 404


def test_delete_user(owner_headers):
    client.post("/register", json={
        "email": "user2@gmail.com",
        "password": "12345"
    })

    with Session(test_engine) as session:
        user = session.query(UserModel).filter_by(
            email="user2@gmail.com"
        ).first()
        user_id = user.id

    response = client.delete(
        f"/admin/user/{user_id}",
        headers=owner_headers
    )

    assert response.status_code == 200


def test_delete_self(owner_headers):
    with Session(test_engine) as session:
        user = session.query(UserModel).filter_by(
            email="owner@gmail.com"
        ).first()
        user_id = user.id

    response = client.delete(
        f"/admin/user/{user_id}",
        headers=owner_headers
    )

    assert response.status_code == 409


def test_delete_owner_by_admin(admin_headers, owner_headers):
    with Session(test_engine) as session:
        user = session.query(UserModel).filter_by(
            email="owner@gmail.com"
        ).first()
        user_id = user.id

    response = client.delete(
        f"/admin/user/{user_id}",
        headers=admin_headers
    )

    assert response.status_code == 403


def test_delete_invalid_user(owner_headers):
    response = client.delete(
        "/admin/user/999",
        headers=owner_headers
    )

    assert response.status_code == 404


def test_get_history(admin_headers):
    response = client.get(
        "/admin/history",
        headers=admin_headers
    )

    assert response.status_code == 200


def test_get_history_invalid_id(admin_headers):
    response = client.get(
        "/admin/history/999",
        headers=admin_headers
    )

    assert response.status_code == 404


def test_admin_without_token():
    response = client.get("/admin/user")

    assert response.status_code == 401