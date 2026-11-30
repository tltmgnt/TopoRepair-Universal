import copy
import unittest
from unittest.mock import patch
from resolver import resolve
from toporepair import canonical, digest


def fixture():
    def release(envs, requires=None):
        return {"artifacts": {env: "a" * 64 for env in envs}, "requires": requires or {}}
    envs = ["py310", "py313"]
    return {"environments": envs, "roots": {"sdk": ["3.57.0"], "audit": ["1.0.0"]},
            "catalog": {"sdk": {"3.57.0": release(envs, {"shared": ["4.1.0", "4.2.9"]})},
                        "audit": {"1.0.0": release(envs, {"shared": ["4.1.0", "4.2.9"]})},
                        "shared": {"4.1.0": release(envs), "4.2.9": release(["py313"])}}}


class ResolverTests(unittest.TestCase):
    def test_compatibility_matrix_and_dependency_order(self):
        result = resolve(fixture())
        report = result["report"]
        self.assertEqual(report["environments"]["py310"]["pins"]["shared"]["version"], "4.1.0")
        self.assertEqual(report["environments"]["py313"]["pins"]["shared"]["version"], "4.2.9")
        self.assertEqual(report["environments"]["py313"]["order"][0], "shared")
        self.assertFalse(report["execution_authorized"])
        self.assertEqual(result["sha256"], digest(canonical(report)))

    def test_conflict_backtracks_to_older_release(self):
        request = fixture()
        request["roots"]["audit"].append("2.0.0")
        release = copy.deepcopy(request["catalog"]["audit"]["1.0.0"])
        release["requires"]["shared"] = ["4.2.9"]
        request["catalog"]["audit"]["2.0.0"] = release
        result = resolve(request)["report"]["environments"]
        self.assertEqual(result["py310"]["pins"]["audit"]["version"], "1.0.0")
        self.assertEqual(result["py313"]["pins"]["audit"]["version"], "2.0.0")

    def test_missing_environment_rejects_whole_request(self):
        request = fixture()
        del request["catalog"]["shared"]["4.1.0"]
        with self.assertRaisesRegex(ValueError, "py310"):
            resolve(request)

    def test_invalid_metadata(self):
        for field, value in (("artifacts", {"py310": "not-a-hash"}), ("requires", {"unknown": ["1.0.0"]})):
            request = fixture()
            request["catalog"]["sdk"]["3.57.0"][field] = value
            with self.assertRaises(ValueError):
                resolve(request)

    def test_cycle_rejected(self):
        request = fixture()
        for release in request["catalog"]["shared"].values():
            release["requires"] = {"sdk": ["3.57.0"]}
        with self.assertRaises(ValueError):
            resolve(request)

    def test_budget_exhaustion(self):
        with patch("resolver.MAX_TRIALS", 1), self.assertRaisesRegex(ValueError, "budget"):
            resolve(fixture())

    def test_deterministic_and_nonmutating(self):
        request = fixture()
        original = copy.deepcopy(request)
        self.assertEqual(resolve(request), resolve(request))
        self.assertEqual(request, original)


if __name__ == "__main__":
    unittest.main()
