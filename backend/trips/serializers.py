from datetime import timedelta
from zoneinfo import ZoneInfo, available_timezones

from django.utils import timezone
from rest_framework import serializers

from .domain.track import haversine_miles
from .services import Trip

# The forecast reaches 16 days; a trip needs up to 48 hours of it after departure, plus margin.
MAX_DAYS_AHEAD = 10


class PlaceSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)
    timezone = serializers.CharField(max_length=64)

    def validate_timezone(self, value):
        if value not in available_timezones():
            raise serializers.ValidationError("Unknown time zone.")
        return value


class TripSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    # Local time at the origin, without an offset: that is what a driver's schedule says.
    departure = serializers.RegexField(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")
    load_lb = serializers.IntegerField(min_value=0, max_value=100_000)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50])

    def validate(self, data):
        a, b = data["origin"], data["destination"]
        if haversine_miles((a["lat"], a["lon"]), (b["lat"], b["lon"])) < 1:
            raise serializers.ValidationError({"destination": "Choose a different destination."})
        data["departure"] = self._departure(data["departure"], a["timezone"])
        return data

    @staticmethod
    def _departure(value, zone):
        try:
            local = serializers.DateTimeField(default_timezone=ZoneInfo(zone)).to_internal_value(
                value
            )
        except serializers.ValidationError as error:
            raise serializers.ValidationError({"departure": error.detail}) from None
        now = timezone.now()
        if local < now - timedelta(hours=1):
            raise serializers.ValidationError({"departure": "Departure is in the past."})
        if local > now + timedelta(days=MAX_DAYS_AHEAD):
            raise serializers.ValidationError(
                {"departure": f"Forecasts allow at most {MAX_DAYS_AHEAD} days ahead."}
            )
        return local

    def to_trip(self) -> Trip:
        data = self.validated_data
        return Trip(
            origin=(data["origin"]["lat"], data["origin"]["lon"]),
            destination=(data["destination"]["lat"], data["destination"]["lon"]),
            departure=data["departure"],
            load_lb=data["load_lb"],
            interval_miles=data["interval_miles"],
        )
