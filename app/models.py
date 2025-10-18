from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from .database import Base


class User(Base):
    __tablename__ = "users"


    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    refresh_tokens = relationship("RefreshToken", back_populates="user", cascade="all, delete-orphan")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"


    id = Column(Integer, primary_key=True)
    jti = Column(String(64), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    revoked = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    expires_at = Column(DateTime(timezone=True), nullable=False)


    user = relationship("User", back_populates="refresh_tokens")

<<<<<<< Updated upstream
=======
    __table_args__ = (UniqueConstraint('jti', name='uq_refreshtoken_jti'),)


# -----------------------------
# Groups & Membership
# -----------------------------
class GroupRole(str, Enum):
    owner = "owner"   # "admin" in brief; creator is the admin/owner
    member = "member"

class ExpenseGroup(Base):
    __tablename__ = "expense_groups"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), index=True)   # keep this
    description = Column(Text, nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    created_by = relationship("User", back_populates="owned_groups")
    members = relationship("ExpenseGroupMember", back_populates="group", cascade="all, delete-orphan")
    expenses = relationship("Expense", back_populates="group", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="group", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="group", cascade="all, delete-orphan")
    recurring_rules = relationship("RecurringExpenseRule", back_populates="group", cascade="all, delete-orphan")
    
class ExpenseGroupMember(Base):
    __tablename__ = "expense_group_members"

    id = Column(Integer, primary_key=True)
    group_id = Column(Integer, ForeignKey("expense_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(SAEnum(GroupRole, name="grouprole"), nullable=False, default=GroupRole.member.value)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    group = relationship("ExpenseGroup", back_populates="members")
    user = relationship("User", back_populates="memberships")

    __table_args__ = (UniqueConstraint("group_id", "user_id", name="uq_group_user"),)


# -----------------------------
# Expenses & Custom Splits
# -----------------------------
class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True)
    group_id = Column(Integer, ForeignKey("expense_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    paid_by_id = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False, default="SGD")
    description = Column(Text, nullable=True)
    date = Column(Date, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    group = relationship("ExpenseGroup", back_populates="expenses")
    splits = relationship("ExpenseSplit", back_populates="expense", cascade="all, delete-orphan")
>>>>>>> Stashed changes

    __table_args__ = (
    UniqueConstraint('jti', name='uq_refreshtoken_jti'),
    )