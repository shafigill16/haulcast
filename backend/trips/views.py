from rest_framework.response import Response
from rest_framework.views import APIView

from .domain.forecast import ForecastGap
from .providers import geocoding
from .providers.errors import NoRoute, ProviderError
from .serializers import TripSerializer
from .services import get_planner, http_client


class ProviderView(APIView):
    """Turns failures of outside services into clear answers instead of a 500."""

    def handle_exception(self, exc):
        if isinstance(exc, (NoRoute, ForecastGap)):
            return Response({"detail": str(exc)}, status=422)
        if isinstance(exc, ProviderError):
            return Response({"detail": str(exc)}, status=502)
        return super().handle_exception(exc)


class PlanTripView(ProviderView):
    throttle_scope = "plan"

    def post(self, request):
        serializer = TripSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(get_planner().plan(serializer.to_trip()))


class PlaceSearchView(ProviderView):
    throttle_scope = "places"

    def get(self, request):
        query = request.query_params.get("q", "").strip()[:100]
        return Response(geocoding.search(http_client(), query) if len(query) >= 2 else [])
