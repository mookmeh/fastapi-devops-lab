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


def main():
    grafana = "http://127.0.0.1:3000/api"
    query_url = f"{grafana}/datasources/proxy/uid/notice-prom/api/v1/query?"
    deadline = time.monotonic() + 120
    last = "starting"
    while time.monotonic() < deadline:
        try:
            get("http://127.0.0.1:8000/notice")
            panels = get(grafana + "/dashboards/uid/notice-api")["dashboard"]["panels"]
            values = {}
            for panel in panels:
                query = panel["targets"][0]["expr"]
                result = get(query_url + urlencode({"query": query}))["data"]["result"]
                values[panel["title"]] = float(result[0]["value"][1])
            if all(math.isfinite(v) for v in values.values()) and values["Prometheus scrape availability"] == 1 and values["Request rate"] > 0:
                print(json.dumps(values, indent=2))
                return
            last = values
        except (URLError, TimeoutError, KeyError, IndexError) as error:
            last = str(error)
        time.sleep(2)
    raise SystemExit(f"Monitoring verification timed out: {last}")


if __name__ == "__main__":
    main()
