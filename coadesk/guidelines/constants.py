"""Shared vocabularies for describing proposed work."""

from django.db import models


class Elevation(models.TextChoices):
    FRONT = "front", "Front (street-facing) elevation"
    SIDE = "side", "Side elevation"
    REAR = "rear", "Rear elevation"
    ROOF = "roof", "Roof"
    SITE = "site", "Site, yard or landscape"
    WHOLE = "whole", "Whole building"


class Action(models.TextChoices):
    REPAIR = "repair", "Repair"
    REPLACE = "replace", "Replace"
    INSTALL = "install", "Install or add new"
    REMOVE = "remove", "Remove"
    ALTER = "alter", "Alter or modify"
    CONSTRUCT = "construct", "Build new"
    DEMOLISH = "demolish", "Demolish"


class Review(models.TextChoices):
    """Review tracks, ordered from lightest to heaviest."""

    NONE = "none", "No certificate needed"
    ADMINISTRATIVE = "administrative", "Administrative approval"
    FULL = "full", "Full commission review"


TRACK_ORDER = {Review.NONE: 0, Review.ADMINISTRATIVE: 1, Review.FULL: 2}

ACTION_VERBS = {
    Action.REPAIR: "Repair",
    Action.REPLACE: "Replace",
    Action.INSTALL: "Install",
    Action.REMOVE: "Remove",
    Action.ALTER: "Alter",
    Action.CONSTRUCT: "Build",
    Action.DEMOLISH: "Demolish",
}

ELEVATION_PHRASES = {
    Elevation.FRONT: "on the front elevation",
    Elevation.SIDE: "on the side elevation",
    Elevation.REAR: "on the rear elevation",
    Elevation.ROOF: "on the roof",
    Elevation.SITE: "on the site",
    Elevation.WHOLE: "across the building",
}


def heavier(a: str, b: str) -> str:
    return a if TRACK_ORDER[Review(a)] >= TRACK_ORDER[Review(b)] else b
