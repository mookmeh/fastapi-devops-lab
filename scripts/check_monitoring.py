"""Verify a real Prometheus scrape and execute the dashboard queries through Grafana."""
import json
import math
import time
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen


def get(url):
    with urlopen(url, timeout=3) as response:
        return json.load(response)


def panel_values(grafana, uid):
    panels = get(f"{grafana}/dashboards/uid/{uid}")["dashboard"]["panels"]
    values = {}
    for panel in panels:
        datasource = panel["datasource"]["uid"]
        query_url = f"{grafana}/datasources/proxy/uid/{datasource}/api/v1/query?"
        query = panel["targets"][0]["expr"]
        result = get(query_url + urlencode({"query": query}))["data"]["result"]
        values[panel["title"]] = float(result[0]["value"][1])
    return values


def main():
    grafana = "http://127.0.0.1:3000/api"
    deadline = time.monotonic() + 120
    last = "starting"
    while time.monotonic() < deadline:
        try:
            get("http://127.0.0.1:8000/notice")
            values = panel_values(grafana, "notice-api")
            values.update(panel_values(grafana, "notice-scrapes"))
            if (all(math.isfinite(v) for v in values.values())
                    and values["Prometheus scrape availability"] == 1
                    and values["Request rate"] > 0
                    and values["Samples per scrape"] > 0):
                print(json.dumps(values, indent=2))
                return
            last = values
        except (URLError, TimeoutError, KeyError, IndexError) as error:
            last = str(error)
        time.sleep(2)
    raise SystemExit(f"Monitoring verification timed out: {last}")


if __name__ == "__main__":
    main()
