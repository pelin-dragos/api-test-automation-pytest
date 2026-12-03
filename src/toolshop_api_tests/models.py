"""Typed models for what the API accepts and returns.

Response models ignore unknown fields on purpose: this layer is for convenient access in tests
and fixtures. Strict contract checks (unexpected or missing fields) belong to the contract tests.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class Address(BaseModel):
    model_config = ConfigDict(extra="ignore")

    street: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postal_code: str | None = None


class UserRegistration(BaseModel):
    """Body of `POST /users/register`. Unknown fields are rejected so typos fail early."""

    model_config = ConfigDict(extra="forbid")

    first_name: str
    last_name: str
    email: str
    password: str
    dob: str  # YYYY-MM-DD; the API requires an age between 18 and 75
    phone: str | None = None
    address: Address | None = None


class User(BaseModel):
    """A user as returned by the API (the fields common to `register` and `me`)."""

    model_config = ConfigDict(extra="ignore")

    id: str
    first_name: str
    last_name: str
    email: str
    dob: str | None = None
    phone: str | None = None
    created_at: str | None = None
    address: Address | None = None


class Token(BaseModel):
    """Body of a successful login or token refresh."""

    model_config = ConfigDict(extra="ignore")

    access_token: str
    token_type: str
    expires_in: int  # seconds


class Brand(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    slug: str | None = None


class ProductImage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str


class Category(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    slug: str | None = None  # absent in nested categories of search and related results
    parent_id: str | None = None


class CategoryNode(Category):
    """A category in `GET /categories/tree`, with its sub-categories."""

    sub_categories: list[CategoryNode] = []

    def leaves(self) -> list[CategoryNode]:
        """The categories without sub-categories; products belong to these."""
        if not self.sub_categories:
            return [self]
        return [leaf for child in self.sub_categories for leaf in child.leaves()]


class Product(BaseModel):
    """A catalogue entry as returned by `GET /products`."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    description: str | None = None
    price: float
    in_stock: bool
    is_rental: bool
    is_location_offer: bool
    is_eco_friendly: bool
    co2_rating: str | None = None
    brand: Brand
    category: Category
    product_image: ProductImage | None = None


class ProductDetail(BaseModel):
    """A product as returned by `GET /products/{id}`."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    description: str | None = None
    price: float
    stock: int | None = None  # null for rental products
    is_rental: bool
    is_location_offer: bool
    co2_rating: str | None = None
    brand: Brand
    category: Category


class ProductPage(BaseModel):
    """One page of `GET /products` or `GET /products/search`."""

    model_config = ConfigDict(extra="ignore")

    current_page: int
    last_page: int
    per_page: int
    total: int
    data: list[Product]


class CartProduct(BaseModel):
    """The product embedded in a cart line."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    price: float
    is_rental: bool
    is_location_offer: bool
    co2_rating: str | None = None


class CartItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    quantity: int
    product_id: str
    discount_percentage: float | None = None
    discounted_price: float | None = None
    product: CartProduct


class Cart(BaseModel):
    """A cart as returned by `GET /carts/{id}`."""

    model_config = ConfigDict(extra="ignore")

    id: str
    additional_discount_percentage: float | None = None
    lat: float | None = None
    lng: float | None = None
    cart_items: list[CartItem]

    def quantity_of(self, product_id: str) -> int:
        """Units of a product in the cart (0 when it is not there)."""
        return sum(item.quantity for item in self.cart_items if item.product_id == product_id)


class InvoiceLine(BaseModel):
    model_config = ConfigDict(extra="ignore")

    quantity: int
    unit_price: float
    discount_percentage: float | None = None
    discounted_price: float | None = None


class Invoice(BaseModel):
    """An invoice as returned by `POST /invoices` and `GET /invoices/{id}`."""

    model_config = ConfigDict(extra="ignore")

    id: str
    invoice_number: str
    user_id: str | None = None
    invoice_date: str | None = None
    status: str | None = None  # not part of the response to POST
    status_message: str | None = None
    subtotal: float
    total: float
    additional_discount_percentage: float | None = None
    additional_discount_amount: float
    eco_discount_percentage: float
    eco_discount_amount: float
    billing_street: str
    billing_city: str
    billing_country: str
    invoicelines: list[InvoiceLine] = []


class InvoiceSummary(BaseModel):
    """An invoice as listed by `GET /invoices` and `GET /invoices/search`.

    The list view leaves out the eco-discount fields and the customer details.
    """

    model_config = ConfigDict(extra="ignore")

    id: str
    invoice_number: str
    user_id: str | None = None
    invoice_date: str | None = None
    status: str | None = None
    subtotal: float
    total: float
    invoicelines: list[InvoiceLine] = []


class InvoicePage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    current_page: int
    last_page: int
    per_page: int
    total: int
    data: list[InvoiceSummary]


class UserPage(BaseModel):
    """A page of users, as returned to administrators by `GET /users` and `GET /users/search`."""

    model_config = ConfigDict(extra="ignore")

    current_page: int
    last_page: int
    total: int
    data: list[User]


class ContactReply(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    message: str


class ContactMessage(BaseModel):
    """A contact message as returned by `POST /messages` and `GET /messages/{id}`."""

    model_config = ConfigDict(extra="ignore")

    id: str
    subject: str
    message: str
    status: str
    user_id: str | None = None
    name: str | None = None
    email: str | None = None
    replies: list[ContactReply] = []


class ContactPage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    current_page: int
    last_page: int
    total: int
    data: list[ContactMessage]


class MailMessage(BaseModel):
    """A message captured by the test mail server."""

    model_config = ConfigDict(extra="ignore")

    id: int
    subject: str
    recipients: list[str]


class Favorite(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    user_id: str
    product_id: str


class Credentials(BaseModel):
    email: str
    password: str


class RegisteredUser(BaseModel):
    """A user created for one test, with the credentials needed to log in as them."""

    user: User
    credentials: Credentials
