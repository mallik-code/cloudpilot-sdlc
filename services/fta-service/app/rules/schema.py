"""Schema for the product-specific rules data (YAML in `rules/<agreement>/`)."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

HsPrefix = Annotated[str, Field(pattern=r"^\d{2}(\d{2}){0,2}$")]


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceRef(_Frozen):
    """Where in the agreement text a rule comes from."""

    document: str = Field(min_length=1)
    annex: str = Field(min_length=1)
    page: int | None = None
    note: str | None = None


class WhollyObtained(_Frozen):
    """Product must be wholly obtained (no non-originating materials)."""

    type: Literal["WO"]


class TariffShift(_Frozen):
    """Change of chapter (CC), heading (CTH) or subheading (CTSH)."""

    type: Literal["CC", "CTH", "CTSH"]
    except_from: tuple[HsPrefix, ...] = ()


class ValueContent(_Frozen):
    """Regional value content: (FOB - VNM) / FOB * 100 >= min_percent."""

    type: Literal["RVC"]
    min_percent: Decimal = Field(gt=0, lt=100)


class AnyOf(_Frozen):
    """Satisfied when at least one child criterion is satisfied."""

    type: Literal["ANY"]
    criteria: tuple[Criterion, ...] = Field(min_length=2)


class AllOf(_Frozen):
    """Satisfied when every child criterion is satisfied."""

    type: Literal["ALL"]
    criteria: tuple[Criterion, ...] = Field(min_length=2)


Criterion = Annotated[
    WhollyObtained | TariffShift | ValueContent | AnyOf | AllOf,
    Field(discriminator="type"),
]
AnyOf.model_rebuild()
AllOf.model_rebuild()


class ProductRule(_Frozen):
    """A product-specific rule covering an inclusive HS range."""

    id: str = Field(min_length=1)
    hs_from: HsPrefix
    hs_to: HsPrefix
    text: str = Field(min_length=1)
    source: SourceRef
    criteria: Criterion

    @model_validator(mode="after")
    def _check_range(self) -> ProductRule:
        if len(self.hs_from) != len(self.hs_to) or self.hs_from > self.hs_to:
            raise ValueError("hs_from and hs_to must be the same length and ordered")
        return self

    def covers(self, hs6: str) -> bool:
        """Return True when the 6-digit code falls inside this rule's range.

        Args:
            hs6: Six-digit HS code.

        Returns:
            Whether the code is inside `hs_from`..`hs_to` at the range's precision.
        """
        prefix = hs6[: len(self.hs_from)]
        return self.hs_from <= prefix <= self.hs_to


class ChapterRules(_Frozen):
    """One YAML file: the rules for one HS chapter."""

    chapter: str = Field(pattern=r"^\d{2}$")
    rules: tuple[ProductRule, ...] = Field(min_length=1)


class AgreementParams(_Frozen):
    """Agreement-wide origin parameters (from `agreement.yaml`)."""

    agreement: str
    name: str
    rules_version: str
    verified: bool
    verification_note: str
    tolerance_percent: Decimal = Field(ge=0, lt=100)
    tolerance_applies_to_excepted_materials: bool
    cumulation_parties: tuple[str, ...] = Field(min_length=1)
    rvc_formula: str
    source: SourceRef
