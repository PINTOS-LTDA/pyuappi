"""Compatibilidade com os imports da primeira versão."""

from .brands.models import Brand, BrandPage
from .pagination import PaginationInfo

__all__ = ["Brand", "BrandPage", "PaginationInfo"]
