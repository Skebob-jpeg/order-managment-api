from fastapi import Depends, HTTPException, APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from models import UserModel, Roles, OrderModel, OrderHistory
from database import get_session
from order_history import OrderHistoryResponse
from orders import OrderResponse
from users import verify_current_user

admin_router = APIRouter()

class User(BaseModel):
    id: int
    email: str
    role: Roles

class UpdateUserRole(BaseModel):
    role: Roles

def verify_role(user):
    if user.role != Roles.admin and user.role != Roles.owner:
        raise HTTPException(status_code=403, detail="Forbidden")

def get_user_or_404(user_id,  session= Depends(get_session),
                    user = Depends(verify_current_user)):
    verify_role(user)
    user = session.get(UserModel, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@admin_router.get("/user", response_model=list[User])
def get_users(session = Depends(get_session), user = Depends(verify_current_user)):
    verify_role(user)
    users = session.execute(select(UserModel)).scalars().all()
    return users

@admin_router.get("/user/{user_id}", response_model=User)
def get_user(user_id: int, user = Depends(get_user_or_404)):
    return user

@admin_router.get("/user/{user_id}/orders", response_model=list[OrderResponse])
def get_user_orders(user_id: int, user = Depends(get_user_or_404)):
    return user.orders

@admin_router.get("/user/{user_id}/history", response_model=list[OrderHistoryResponse])
def get_user_history(user_id: int, user = Depends(get_user_or_404), session = Depends(get_session)):
    order_history = session.execute(select(OrderHistory).where(OrderHistory.order_id == OrderModel.id,
                                                               OrderModel.user_id == user.id)).scalars().all()
    return order_history

@admin_router.patch("/user/{user_id}/role")
def update_user_role(user_id: int, role:UpdateUserRole, target_user = Depends(get_user_or_404),
                     current_user= Depends(verify_current_user), session = Depends(get_session)):
    if target_user.id == current_user.id:
        raise HTTPException(status_code=409, detail="You can't update your role")
    if current_user.role != Roles.owner:
        raise HTTPException(status_code=403, detail="Forbidden")
    target_user.role = role.role
    session.commit()
    return {"message" : "Role updated successfully", "id" : target_user.id}

@admin_router.get("/order", response_model=list[OrderResponse])
def get_all_orders(session = Depends(get_session), user = Depends(verify_current_user)):
    verify_role(user)
    orders = session.execute(select(OrderModel)).scalars().all()
    return orders

@admin_router.get("/order/{order_id}", response_model=OrderResponse)
def get_order(order_id,  session= Depends(get_session), user = Depends(verify_current_user)):
    verify_role(user)
    order = session.get(OrderModel, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@admin_router.delete("/user/{user_id}")
def delete_user(user_id: int, session = Depends(get_session),
                user = Depends(verify_current_user), target_user = Depends(get_user_or_404)):
    if user.role != Roles.owner and target_user.role == Roles.owner:
        raise HTTPException(status_code=403, detail="Forbidden")
    if user.id == target_user.id:
        raise HTTPException(status_code=409, detail="You can't delete yourself")
    session.delete(target_user)
    session.commit()
    return {"message" : "User deleted successfully", "id" : user_id}

@admin_router.get("/history", response_model=list[OrderHistoryResponse])
def get_history(session = Depends(get_session), user = Depends(verify_current_user)):
    verify_role(user)
    history = session.execute(select(OrderHistory)).scalars().all()
    return history

@admin_router.get("/history/{history_id}", response_model=OrderHistoryResponse)
def get_history_id(history_id : int, session = Depends(get_session), user = Depends(verify_current_user)):
    verify_role(user)
    history = session.get(OrderHistory, history_id)
    if history is None:
        raise HTTPException(status_code=404, detail="History not found")
    return history

