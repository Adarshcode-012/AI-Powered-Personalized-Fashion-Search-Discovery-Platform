"""Import all models so Alembic can inspect the complete schema."""
from app.models.user import User
from app.models.product import Product
from app.models.product_attribute import ProductAttribute
from app.models.event import Event
from app.models.order import Order
from app.models.review import Review
from app.models.search_query import SearchQuery
from app.models.recommendation import Recommendation
from app.models.experiment import Experiment
from app.models.experiment_assignment import ExperimentAssignment
from app.models.experiment_exposure import ExperimentExposure

__all__ = [
    "User", "Product", "ProductAttribute", "Event", "Order", "Review",
    "SearchQuery", "Recommendation", "Experiment", "ExperimentAssignment",
    "ExperimentExposure",
]
