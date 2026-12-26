"""Beesite job search API (Deutsche Bank career platform; endpoint and payload reconstructed from
careers.db.com's jobplatform.js and verified live 2026-12-27).

GET https://api-deutschebank.beesite.de/search/?data={urlencoded JSON}
→ {"SearchResult": {"SearchResultCountAll": n, "SearchResultItems": [{"MatchedObjectDescriptor": {...}}]}}

Pagination: `SearchParameters.FirstItem` (1-based) + `CountItem`; **no `SearchCriteria` key** — the key
with an empty value makes the API answer HTTP 500 (tested). Sort: PublicationStartDate DESC. The
descriptor carries the description (PositionFormattedDescription.Content), so there is no detail request.

params: language (optional, default "DE"), limit (optional, default 100; 100 verified).
"""

import json
import urllib.parse
from typing import Any, Mapping

from ..http import Http, checked_get
from . import Fetched, SchemaDrift, check_required

BASE = "https://api-deutschebank.beesite.de/search/"
# The descriptor field list careers.db.com's own frontend sends (jobplatform.js, 2026-12-11 build).
DESCRIPTOR = ["Facet:ProfessionCategory", "Facet:UserArea.ProDivision", "Facet:Profession",
              "Facet:PositionLocation.CountrySubDivision", "Facet:PositionOfferingType.Code",
              "Facet:PositionSchedule.Code", "Facet:PositionLocation.City", "Facet:PositionLocation.Country",
              "Facet:JobCategory.Code", "Facet:CareerLevel.Code", "Facet:PositionHiringYear",
              "Facet:PositionFormattedDescription.Content", "PositionID", "PositionTitle", "PositionURI",
              "ScoreThreshold", "OrganizationName", "PositionFormattedDescription.Content",
              "PositionLocation.CountryName", "PositionLocation.CountrySubDivisionName",
              "PositionLocation.CityName", "PositionLocation.Longitude", "PositionLocation.Latitude",
              "PositionIndustry.Name", "JobCategory.Name", "CareerLevel.Name", "PositionSchedule.Name",
              "PositionOfferingType.Name", "PublicationStartDate", "UserArea.GradEduInstCountry",
              "PositionImport", "PositionHiringYear", "PositionID"]
REQUIRED = ["PositionID", "PositionTitle"]


def fetch(http: Http, params: Mapping[str, Any]) -> Fetched:
    language = params.get("language", "DE")
    limit = int(params.get("limit", 100))
    postings, first, reported = [], 1, None
    while True:
        data = {"LanguageCode": language,
                "SearchParameters": {"FirstItem": first, "CountItem": limit,
                                     "MatchedObjectDescriptor": DESCRIPTOR,
                                     "Sort": [{"Criterion": "PublicationStartDate", "Direction": "DESC"}]}}
        body = json.loads(checked_get(http, BASE + "?data=" + urllib.parse.quote(json.dumps(data))))
        result = body.get("SearchResult")
        if not isinstance(result, dict):
            raise SchemaDrift("answer has no SearchResult")
        if reported is None:
            reported = result.get("SearchResultCountAll")
            if reported is None:
                raise SchemaDrift("answer has no SearchResultCountAll")
        items = result.get("SearchResultItems") or []
        for item in items:
            descriptor = item.get("MatchedObjectDescriptor") or {}
            postings.append((str(descriptor.get("PositionID") or item.get("MatchedObjectId")), descriptor))
        first += len(items) or limit
        if len(items) < limit or first - 1 >= reported:
            break
    check_required([p for _, p in postings], REQUIRED)
    return Fetched(postings, reported)
