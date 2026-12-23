
from fastapi import HTTPException, Depends

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from models import Base, OrderModel

engine = create_engine('sqlite:///database.db')
Base.metadata.create_all(engine)

def get_session():
    with Session(engine) as session:
        yield session


def get_order_or_404(order_id,  session= Depends(get_session)):
    order = session.get(OrderModel, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order
