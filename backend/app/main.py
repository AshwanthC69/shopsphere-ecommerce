"""ShopSphere Phase 1 FastAPI application and operational health endpoints."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.auth import (
    AuthServiceUnavailable,
    InvalidAccessToken,
    Principal,
    verify_access_token,
)
from app.config import ConfigurationError, Settings
from app.db import (
    AdminForbidden,
    CheckoutResult,
    DatabaseUnavailable,
    IdempotencyConflict,
    OrderNotFound,
    OrderRejected,
    check_database,
    create_order,
    get_customer_order,
    get_customer_profile,
    list_all_orders,
    list_customer_orders,
    list_public_products,
    save_customer_profile,
    update_order_status,
)
from app.logging_config import configure_logging

logger = logging.getLogger("shopsphere.api")

CatalogSort = Literal["featured", "name", "price_asc", "price_desc", "rating"]


def load_settings() -> tuple[Settings | None, bool]:
    """Return settings and whether configuration is valid, without leaking values."""

    try:
        return Settings.from_environment(), True
    except ConfigurationError as exc:
        logger.error("application configuration is invalid: %s", exc)
        return None, False


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        settings = Settings.from_environment()
        configure_logging(settings.log_level)
        logger.info("application startup", extra={"environment": settings.environment})
    except ConfigurationError as exc:
        configure_logging("INFO")
        logger.error("application startup configuration is invalid: %s", exc)
        raise RuntimeError("ShopSphere API configuration is invalid") from None
    yield
    logger.info("application shutdown")


app = FastAPI(title="ShopSphere API", version="0.1.0", lifespan=lifespan)
try:
    cors_origin = Settings.from_environment().frontend_origin
except ConfigurationError:
    cors_origin = "http://localhost:5173"
app.add_middleware(
    CORSMiddleware,
    allow_origins=[cors_origin],
    allow_methods=["GET", "POST", "PATCH", "PUT"],
    allow_headers=["Accept", "Authorization", "Content-Type", "Idempotency-Key"],
    allow_credentials=False,
)
bearer_scheme = HTTPBearer(auto_error=False)


class ShippingAddress(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=7, max_length=30)
    address_line1: str = Field(min_length=1, max_length=200)
    address_line2: str | None = Field(default=None, max_length=200)
    city: str = Field(min_length=1, max_length=100)
    state: str = Field(min_length=1, max_length=100)
    postal_code: str = Field(min_length=6, max_length=6, pattern=r"^[0-9]{6}$")
    country: str = Field(min_length=2, max_length=80)


class OrderItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    quantity: int = Field(strict=True, ge=1, le=99)


class CreateOrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[OrderItemInput] = Field(min_length=1, max_length=50)
    shipping_address: ShippingAddress

    @model_validator(mode="after")
    def product_ids_must_be_unique(self) -> CreateOrderInput:
        product_ids = [item.product_id for item in self.items]
        if len(product_ids) != len(set(product_ids)):
            raise ValueError("Each product may appear only once")
        return self


class CustomerProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=7, max_length=30)


class UpdateStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["confirmed", "processing", "shipped", "delivered", "cancelled"]


class ProductCategoryOutput(BaseModel):
    id: UUID
    name: str
    slug: str


class ProductOutput(BaseModel):
    id: UUID
    name: str
    description: str
    price_paise: int
    image_path: str
    rating: float
    is_featured: bool
    stock_available: bool
    category: ProductCategoryOutput


class ProductPageOutput(BaseModel):
    items: list[ProductOutput]
    total: int
    limit: int
    offset: int


def _settings() -> Settings:
    try:
        return Settings.from_environment()
    except ConfigurationError:
        raise HTTPException(status_code=503, detail="Service configuration is unavailable") from None


def _database_settings(settings: Settings) -> tuple[str, int]:
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    return settings.database_url, settings.database_connect_timeout


async def authenticated_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Bearer"})
    try:
        return await asyncio.to_thread(verify_access_token, credentials.credentials, _settings())
    except InvalidAccessToken:
        raise HTTPException(status_code=401, detail="Invalid access token", headers={"WWW-Authenticate": "Bearer"}) from None
    except AuthServiceUnavailable:
        raise HTTPException(status_code=503, detail="Authentication service is unavailable") from None


def _database_error() -> HTTPException:
    logger.error("commerce database operation failed")
    return HTTPException(status_code=503, detail="Commerce service is temporarily unavailable")


@app.get("/health/live", tags=["health"])
async def liveness() -> dict[str, str]:
    """Report that the API process is running; independent of external services."""

    return {"status": "alive"}


@app.get("/health/database", tags=["health"])
async def database_health(response: Response) -> dict[str, str]:
    settings, valid = load_settings()
    if not valid or settings is None:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable", "database": "invalid_configuration"}
    try:
        await asyncio.to_thread(check_database, settings.database_url, settings.database_connect_timeout)
    except DatabaseUnavailable as exc:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        logger.warning("database health check failed: %s", exc)
        state = "not_configured" if not settings.database_url else "unavailable"
        return {"status": "unavailable", "database": state}
    return {"status": "ok", "database": "connected"}


@app.get("/health/ready", tags=["health"])
async def readiness(response: Response) -> dict[str, str]:
    """Report readiness only when configuration and PostgreSQL are healthy."""

    result = await database_health(response)
    if response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE:
        return {"status": "not_ready", "database": result["database"]}
    return {"status": "ready", "database": "connected"}


@app.get("/api/products", response_model=ProductPageOutput, tags=["catalog"])
async def public_products(
    search: Annotated[str | None, Query(max_length=100)] = None,
    category: Annotated[str | None, Query(max_length=80, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")] = None,
    sort: CatalogSort = "featured",
    limit: Annotated[int, Query(ge=1, le=100)] = 24,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> ProductPageOutput:
    """Return a public catalog page with validated filters and stable sorting."""

    settings = _settings()
    database_url, timeout = _database_settings(settings)
    normalized_search = search.strip() if search else None
    try:
        page = await asyncio.to_thread(
            list_public_products,
            database_url,
            timeout,
            normalized_search,
            category,
            sort,
            limit,
            offset,
        )
    except DatabaseUnavailable:
        logger.error("public catalog database operation failed")
        raise HTTPException(status_code=503, detail="Catalog is temporarily unavailable") from None

    items = [
        {
            "id": product["id"],
            "name": product["name"],
            "description": product["description"],
            "price_paise": product["price_paise"],
            "image_path": product["image_path"],
            "rating": product["rating"],
            "is_featured": product["is_featured"],
            "stock_available": product["stock_available"],
            "category": {
                "id": product["category_id"],
                "name": product["category_name"],
                "slug": product["category_slug"],
            },
        }
        for product in page["items"]
    ]
    return ProductPageOutput(**{**page, "items": items})


@app.post("/orders", status_code=status.HTTP_201_CREATED, tags=["orders"])
async def create_customer_order(
    payload: CreateOrderInput,
    user: Annotated[Principal, Depends(authenticated_user)],
    response: Response,
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> dict[str, Any]:
    settings = _settings()
    database_url, timeout = _database_settings(settings)
    try:
        result: CheckoutResult = await asyncio.to_thread(
            create_order, database_url, timeout, user.user_id, idempotency_key,
            [(item.product_id, item.quantity) for item in payload.items],
            payload.shipping_address.model_dump(exclude_none=True),
            settings.reservation_seconds,
        )
        response.status_code = status.HTTP_200_OK if result.replayed else status.HTTP_201_CREATED
        response.headers["Idempotent-Replay"] = "true" if result.replayed else "false"
        return result.order
    except OrderRejected as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except IdempotencyConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except DatabaseUnavailable:
        raise _database_error() from None


@app.get("/profile", tags=["customers"])
async def customer_profile(user: Annotated[Principal, Depends(authenticated_user)]) -> dict[str, Any]:
    database_url, timeout = _database_settings(_settings())
    try:
        return await asyncio.to_thread(get_customer_profile, database_url, timeout, user.user_id)
    except DatabaseUnavailable:
        raise _database_error() from None


@app.put("/profile", tags=["customers"])
async def update_customer_profile(
    payload: CustomerProfileInput,
    user: Annotated[Principal, Depends(authenticated_user)],
) -> dict[str, Any]:
    database_url, timeout = _database_settings(_settings())
    try:
        return await asyncio.to_thread(
            save_customer_profile, database_url, timeout, user.user_id, payload.full_name, payload.phone
        )
    except DatabaseUnavailable:
        raise _database_error() from None


@app.get("/orders", tags=["orders"])
async def customer_orders(user: Annotated[Principal, Depends(authenticated_user)]) -> list[dict[str, Any]]:
    database_url, timeout = _database_settings(_settings())
    try:
        return await asyncio.to_thread(list_customer_orders, database_url, timeout, user.user_id)
    except DatabaseUnavailable:
        raise _database_error() from None


@app.get("/orders/{order_id}", tags=["orders"])
async def customer_order(order_id: UUID, user: Annotated[Principal, Depends(authenticated_user)]) -> dict[str, Any]:
    database_url, timeout = _database_settings(_settings())
    try:
        return await asyncio.to_thread(get_customer_order, database_url, timeout, user.user_id, order_id)
    except OrderNotFound:
        raise HTTPException(status_code=404, detail="Order not found") from None
    except DatabaseUnavailable:
        raise _database_error() from None


@app.get("/admin/orders", tags=["admin"])
async def admin_orders(user: Annotated[Principal, Depends(authenticated_user)]) -> list[dict[str, Any]]:
    settings = _settings()
    database_url, timeout = _database_settings(settings)
    try:
        return await asyncio.to_thread(list_all_orders, database_url, timeout, user.user_id)
    except AdminForbidden:
        raise HTTPException(status_code=403, detail="Admin access required") from None
    except DatabaseUnavailable:
        raise _database_error() from None


@app.patch("/admin/orders/{order_id}/status", tags=["admin"])
async def admin_update_order_status(
    order_id: UUID,
    payload: UpdateStatusInput,
    user: Annotated[Principal, Depends(authenticated_user)],
) -> dict[str, Any]:
    settings = _settings()
    database_url, timeout = _database_settings(settings)
    try:
        return await asyncio.to_thread(
            update_order_status, database_url, timeout, user.user_id, order_id, payload.status
        )
    except AdminForbidden:
        raise HTTPException(status_code=403, detail="Admin access required") from None
    except OrderNotFound:
        raise HTTPException(status_code=404, detail="Order not found") from None
    except OrderRejected as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except DatabaseUnavailable:
        raise _database_error() from None
