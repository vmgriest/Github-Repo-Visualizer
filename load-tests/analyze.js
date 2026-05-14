import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  stages: [
    { duration: "20s", target: 10 },
    { duration: "40s", target: 25 },
    { duration: "20s", target: 0 },
  ],
  thresholds: {
    http_req_failed: ["rate<0.05"],
    http_req_duration: ["p(95)<8000"],
  },
};

export default function () {
  const payload = JSON.stringify({
    repo_url: "https://github.com/tiangolo/fastapi",
  });

  const response = http.post("http://localhost:8000/api/analyze", payload, {
    headers: { "Content-Type": "application/json" },
  });

  check(response, {
    "status is 200": (res) => res.status === 200,
    "has diagram": (res) => res.json("diagram_mermaid")?.startsWith("graph TD"),
  });

  sleep(1);
}

