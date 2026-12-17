from __future__ import annotations

from django.db import models
from django.urls import reverse
from django.utils.text import slugify


class District(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    designated_on = models.DateField(null=True, blank=True)
    boundary = models.JSONField(
        null=True, blank=True, help_text="GeoJSON Polygon geometry of the district boundary."
    )
    streets = models.JSONField(
        null=True,
        blank=True,
        help_text="GeoJSON FeatureCollection of street centre lines (used when map tiles are off).",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:200]
        super().save(*args, **kwargs)


class Property(models.Model):
    class Status(models.TextChoices):
        LANDMARK = "landmark", "Individual landmark"
        CONTRIBUTING = "contributing", "Contributing"
        NON_CONTRIBUTING = "non_contributing", "Non-contributing"
        VACANT = "vacant", "Vacant lot"

    district = models.ForeignKey(
        District, null=True, blank=True, on_delete=models.SET_NULL, related_name="properties"
    )
    address = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    parcel_id = models.CharField("parcel ID", max_length=60, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CONTRIBUTING)
    construction_date = models.CharField(max_length=60, blank=True, help_text='Free text, e.g. "c. 1885".')
    architectural_style = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    footprint = models.JSONField(
        null=True,
        blank=True,
        help_text="GeoJSON Polygon geometry of the building footprint.",
    )
    photo = models.ImageField(upload_to="properties/", blank=True)

    class Meta:
        ordering = ["address"]
        verbose_name_plural = "properties"

    def __str__(self) -> str:
        return self.address

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.address)[:240] or "property"
            slug, n = base, 2
            while Property.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("properties:detail", args=[self.slug])

    @property
    def is_historic(self) -> bool:
        return self.status in {self.Status.LANDMARK, self.Status.CONTRIBUTING}

    @property
    def status_class(self) -> str:
        return self.status.replace("_", "-")

    def geojson_feature(self) -> dict:
        geometry = self.footprint
        if not geometry and self.latitude is not None and self.longitude is not None:
            geometry = {"type": "Point", "coordinates": [float(self.longitude), float(self.latitude)]}
        return {
            "type": "Feature",
            "id": self.pk,
            "geometry": geometry,
            "properties": {
                "id": self.pk,
                "address": self.address,
                "status": self.status,
                "status_label": self.get_status_display(),
                "style": self.architectural_style,
                "date": self.construction_date,
                "url": self.get_absolute_url(),
                "apply_url": reverse("applications:apply") + f"?property={self.slug}",
                "lat": float(self.latitude) if self.latitude is not None else None,
                "lng": float(self.longitude) if self.longitude is not None else None,
            },
        }
