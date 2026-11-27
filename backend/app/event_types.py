ALL_EVENT_TYPES = {
    "search", "impression", "click", "wishlist", "add_to_cart", "purchase",
    "query_reformulation", "filter_use", "sort_change", "session_exit",
}

CLIENT_EMITTABLE_EVENT_TYPES = {
    "impression", "click", "wishlist", "add_to_cart",
    "filter_use", "sort_change", "session_exit",
}

PRODUCT_SCOPED_EVENT_TYPES = {"impression", "click", "wishlist", "add_to_cart", "purchase"}

QUERY_SCOPED_EVENT_TYPES = {"search", "query_reformulation"}
