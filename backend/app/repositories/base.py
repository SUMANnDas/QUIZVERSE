"""Repository helpers for BSON ObjectId serialization and pagination."""

import math
from typing import Any, Dict, List, Optional, Tuple
from bson import ObjectId

from app.security.sanitizer import parse_object_id


def serialize_doc(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Convert top-level _id and nested ObjectIds cleanly into string IDs."""
    if doc is None:
        return None
    out: Dict[str, Any] = {}
    for k, v in doc.items():
        if k == "_id":
            out["id"] = str(v)
        elif isinstance(v, ObjectId):
            out[k] = str(v)
        elif isinstance(v, list):
            out[k] = [str(item) if isinstance(item, ObjectId) else item for item in v]
        else:
            out[k] = v
    return out


async def paginate_collection(
    collection: Any,
    query: Dict[str, Any],
    page: int = 1,
    page_size: int = 20,
    sort: Optional[List[Tuple[str, int]]] = None,
    projection: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """Run paginated MongoDB query returning items and pagination metadata."""
    page = max(1, page)
    page_size = max(1, min(page_size, 200))
    total = await collection.count_documents(query)
    cursor = collection.find(query, projection) if projection is not None else collection.find(query)
    if sort:
        cursor = cursor.sort(sort)
    cursor = cursor.skip((page - 1) * page_size).limit(page_size)
    raw_items = await cursor.to_list(length=page_size)
    items = [serialize_doc(doc) for doc in raw_items]
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def oid(val: str, label: str = "id") -> ObjectId:
    return parse_object_id(val, label=label)
