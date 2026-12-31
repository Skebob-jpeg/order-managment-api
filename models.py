from enum import Enum
import datetime

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import Enum as SQLAlchemyEnum, func, ForeignKey

class Base(DeclarativeBase):
    pass

class OrderStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    shipped = "shipped"
    delivered = "delivered"
    cancelled = "cancelled"

class Roles(str, Enum):
    user = "user"
    admin = "admin"
    owner = "owner"

class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True, index=True)
    hashed_password: Mapped[str]
    role: Mapped[Roles] = mapped_column(SQLAlchemyEnum(Roles), default=Roles.user)
    orders: Mapped[list["OrderModel"]] = relationship(back_populates="user", passive_deletes=True)

class OrderModel(Base):
    __tablename__ = "orders"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    id: Mapped[int] = mapped_column(primary_key=True)
    product: Mapped[str]
    quantity: Mapped[int]
    status: Mapped[OrderStatus] = mapped_column(SQLAlchemyEnum(OrderStatus), default=OrderStatus.pending)
    user: Mapped["UserModel"] = relationship(back_populates="orders")

class OrderHistory(Base):
    __tablename__ = "order_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    changed_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    old_status: Mapped[OrderStatus]
    new_status: Mapped[OrderStatus]
    changed_at: Mapped[datetime.datetime] = mapped_column(server_default=func.now())
    order: Mapped["OrderModel"] = relationship()