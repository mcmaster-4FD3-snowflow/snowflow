"""Google Maps Distance Matrix"""
import requests
import polyline


def get_duration_matrix(locations, api_key):
    url = "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
    waypoints = [
        {"waypoint": {"location": {"latLng": {"latitude": loc["lat"], "longitude": loc["lng"]}}}}
        for loc in locations
    ]
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "originIndex,destinationIndex,duration,condition",
    }
    body = {
        "origins": waypoints,
        "destinations": waypoints,
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_UNAWARE",
    }

    resp = requests.post(url, headers=headers, json=body)
    if resp.status_code != 200:
        raise RuntimeError(f"Matrix API failed [{resp.status_code}]: {resp.text}")

    n = len(locations)
    matrix = [[0] * n for _ in range(n)]

    for item in resp.json():
        if item.get("condition") == "ROUTE_EXISTS" and "duration" in item:
            sec = int(item["duration"].replace("s", ""))
            matrix[item["originIndex"]][item["destinationIndex"]] = sec
        else:
            matrix[item["originIndex"]][item["destinationIndex"]] = 999999

    return matrix

def get_route_polyline(ordered_coords, api_key):
    url = "https://routes.googleapis.com/directions/v2:computeRoutes"
    origin = {"location": {"latLng": {"latitude": ordered_coords[0][0], "longitude": ordered_coords[0][1]}}}
    dest = {"location": {"latLng": {"latitude": ordered_coords[-1][0], "longitude": ordered_coords[-1][1]}}}
    intermediates = [
        {"location": {"latLng": {"latitude": pt[0], "longitude": pt[1]}}}
        for pt in ordered_coords[1:-1]
    ]

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "routes.polyline.encodedPolyline",
    }
    body = {
        "origin": origin,
        "destination": dest,
        "intermediates": intermediates,
        "travelMode": "DRIVE",
        "polylineEncoding": "ENCODED_POLYLINE",
    }

    resp = requests.post(url, headers=headers, json=body)
    if resp.status_code != 200:
        raise RuntimeError(f"Directions API failed: {resp.text}")

    data = resp.json()
    encoded = data["routes"][0]["polyline"]["encodedPolyline"]
    return polyline.decode(encoded)
