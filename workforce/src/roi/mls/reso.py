"""Read-only RESO Web API client for a brokerage's licensed MLS feed.

Only GET. The token is the feed token the MLS (or its data vendor) issued to the brokerage; it comes from the
Vault and never appears in an error, a log line or a model prompt. Field names are the RESO Data Dictionary's.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

FIELDS = ["ListingKey", "ListingId", "StandardStatus", "ListPrice", "ClosePrice", "CloseDate", "BedroomsTotal",
          "BathroomsTotalInteger", "LivingArea", "YearBuilt", "PropertyType", "PropertySubType", "City",
          "PostalCode", "UnparsedAddress", "ModificationTimestamp", "DaysOnMarket", "Latitude", "Longitude",
          "OriginalListPrice"]


class MLSError(Exception):
    def __init__(self, msg, status: int | None = None):
        super().__init__(msg)
        self.status = status


def _q(v: str) -> str:
    return "'" + str(v).replace("'", "''") + "'"


def build_filter(c: dict) -> str:
    """Criteria dict -> OData $filter. Keys: statuses, min_price, max_price, min_beds, min_baths, cities, zips,
    property_type, modified_since (ISO), closed_since (ISO date)."""
    parts = []
    if c.get("statuses"):
        parts.append("(" + " or ".join(f"StandardStatus eq {_q(s)}" for s in c["statuses"]) + ")")
    if c.get("min_price") is not None:
        parts.append(f"ListPrice ge {int(c['min_price'])}")
    if c.get("max_price") is not None:
        parts.append(f"ListPrice le {int(c['max_price'])}")
    if c.get("min_beds") is not None:
        parts.append(f"BedroomsTotal ge {int(c['min_beds'])}")
    if c.get("min_baths") is not None:
        parts.append(f"BathroomsTotalInteger ge {int(c['min_baths'])}")
    if c.get("cities"):
        parts.append("(" + " or ".join(f"City eq {_q(x)}" for x in c["cities"]) + ")")
    if c.get("zips"):
        parts.append("(" + " or ".join(f"PostalCode eq {_q(x)}" for x in c["zips"]) + ")")
    if c.get("property_type"):
        parts.append(f"PropertyType eq {_q(c['property_type'])}")
    if c.get("modified_since"):
        parts.append(f"ModificationTimestamp gt {c['modified_since']}")
    if c.get("closed_since"):
        parts.append(f"CloseDate ge {c['closed_since'][:10]}")
    return " and ".join(parts)


def normalize(r: dict) -> dict:
    """A RESO Property record as ROI's listing row."""
    num = lambda k: r.get(k) if isinstance(r.get(k), (int, float)) else None
    return {"listing_key": str(r.get("ListingKey") or r.get("ListingId") or ""), "listing_id": r.get("ListingId"),
            "status": (r.get("StandardStatus") or "").strip(), "price": num("ListPrice"),
            "close_price": num("ClosePrice"), "close_date": r.get("CloseDate"), "beds": num("BedroomsTotal"),
            "baths": num("BathroomsTotalInteger"), "sqft": num("LivingArea"), "year_built": num("YearBuilt"),
            "property_type": r.get("PropertyType"), "city": r.get("City"), "zip": r.get("PostalCode"),
            "address": r.get("UnparsedAddress"), "modified_at": r.get("ModificationTimestamp"),
            "days_on_market": num("DaysOnMarket"), "latitude": num("Latitude"), "longitude": num("Longitude"),
            "original_price": num("OriginalListPrice")}


class RESO:
    def __init__(self, base_url: str, token: str, resource: str = "Property", timeout: int = 30,
                 retries: int = 2, max_wait_seconds: float = 30, sleep=time.sleep, opener=None):
        if not base_url or not token:
            raise MLSError("MLS feed not configured (base_url and Vault token required)")
        self.base, self.resource = base_url.rstrip("/"), resource
        self._token, self.timeout, self.retries, self.max_wait, self.sleep = token, timeout, retries, max_wait_seconds, sleep
        self.open = opener or urllib.request.urlopen

    def _get(self, url: str) -> dict:
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(url, method="GET", headers={
                "Authorization": f"Bearer {self._token}", "Accept": "application/json"})
            try:
                with self.open(req, timeout=self.timeout) as r:
                    raw = r.read()
                    return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < self.retries:
                    try:
                        wait = float(e.headers.get("Retry-After") or 10)
                    except (TypeError, ValueError):
                        wait = 10.0
                    if wait <= self.max_wait:
                        self.sleep(wait)
                        continue
                # never echo the URL's query or the token back; the status is enough to act on
                raise MLSError(f"MLS feed GET {self.resource} -> {e.code}", e.code)
            except urllib.error.URLError as e:
                raise MLSError(f"MLS feed unreachable: {getattr(e, 'reason', e)}")
        raise MLSError("MLS feed: retries exhausted", 429)

    def query(self, filter_: str = "", top: int = 50, orderby: str | None = None, max_pages: int = 1,
              select: list[str] | None = None) -> list[dict]:
        params = {"$top": str(top), "$select": ",".join(select or FIELDS)}
        if filter_:
            params["$filter"] = filter_
        if orderby:
            params["$orderby"] = orderby
        url = f"{self.base}/{self.resource}?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
        out = []
        for _ in range(max_pages):
            data = self._get(url)
            out += data.get("value", [])
            nxt = data.get("@odata.nextLink")
            if not nxt:
                break
            url = nxt if nxt.startswith("http") else f"{self.base}/{nxt.lstrip('/')}"
        return out

    def probe(self) -> dict:
        try:
            self.query(top=1, select=["ListingKey"])
            return {"ok": True, "detail": "read ok"}
        except MLSError as e:
            return {"ok": False, "detail": str(e)}
