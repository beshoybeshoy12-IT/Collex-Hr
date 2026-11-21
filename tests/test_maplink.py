"""Google Maps links → coordinates for work locations."""

from apps.attendance.maplink import coordinates, from_link

from .conftest import client_for


def test_link_formats():
    assert coordinates("https://www.google.com/maps/place/X/@30.04,31.23,17z/data=!3m1!4b1!4m6!3m5!1s0x0:0x0!8m2!3d30.0444196!4d31.2357116") == (30.04442, 31.235712)
    assert coordinates("https://www.google.com/maps?q=30.0444,31.2357") == (30.0444, 31.2357)
    assert coordinates("https://www.google.com/maps/search/?api=1&query=30.1,31.2") == (30.1, 31.2)
    assert coordinates("https://www.google.com/maps/@30.0500,31.2400,15z") == (30.05, 31.24)
    assert coordinates("30.0444, 31.2357") == (30.0444, 31.2357)
    assert coordinates("https://www.google.com/maps/place/Cairo") is None
    assert coordinates("100, 200") is None
    # only Google links are read
    assert from_link("https://example.com/@30.1,31.2,15z") is None


def test_endpoint(hr, employee):
    c = client_for(hr)
    r = c.post("/api/v1/attendance/locations/map-link/", {"url": "https://maps.google.com/?q=29.9,31.1"}, format="json")
    assert r.status_code == 200 and r.data["data"]["latitude"] == "29.900000"
    assert c.post("/api/v1/attendance/locations/map-link/", {"url": "nothing"}, format="json").status_code == 400
    assert client_for(employee).post("/api/v1/attendance/locations/map-link/", {"url": "30,31"}, format="json").status_code == 403
