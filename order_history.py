import datetime

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_session
from models import OrderHistory, OrderStatus, OrderModel
from fastapi import APIRouter, Depends, HTTPException

from users import verify_current_user

order_history_router = APIRouter()

class OrderHistoryResponse(BaseModel):
    id: int
    order_id: int
    changed_by_id: int
    old_status: OrderStatus
    new_status: OrderStatus
    changed_at: datetime.datetime

    model_config = {"from_attributes" : True}

def add_to_history(order_history: OrderHistory, session: Session):
    session.add(order_history)

@order_history_router.get("", response_model=list[OrderHistoryResponse])
def get_history(session = Depends(get_session), user = Depends(verify_current_user)):
    order_history = session.execute(select(OrderHistory).where(OrderHistory.order_id == OrderModel.id,
                                                               OrderModel.user_id == user.id)).scalars().all()
    return order_history

@order_history_router.get("/{history_id}", response_model=OrderHistoryResponse)
def get_history_id(history_id : int, session = Depends(get_session), user = Depends(verify_current_user)):
    history = session.get(OrderHistory, history_id)
    if history is None:
        raise HTTPException(status_code=404, detail="History not found")
    order = history.order
    if user.id != order.user_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    return history