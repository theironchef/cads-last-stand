"""All item families, in a fixed order."""
from .fam_base import FAMILIES
from . import fam_prim, fam_contact, fam_feature, fam_combo  # noqa: F401  (importing registers them)

__all__ = ["FAMILIES"]
