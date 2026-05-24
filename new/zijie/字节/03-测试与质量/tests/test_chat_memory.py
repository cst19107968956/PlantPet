import tempfile
import unittest
from unittest.mock import patch

import _paths  # noqa: F401
from chat_memory import ChatMemory


class ChatMemoryProfileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.memory_dir = patch.object(ChatMemory, "MEMORY_DIR", self.tmp.name)
        self.memory_dir.start()

    def tearDown(self):
        self.memory_dir.stop()
        self.tmp.cleanup()

    def test_lower_confidence_diagnosis_does_not_replace_locked_profile(self):
        first_profile = {
            "plantName": "\u7eff\u841d",
            "confidence": 0.72,
            "leafShape": "\u5fc3\u5f62\u53f6",
            "mainColor": "#44aa55",
        }
        ChatMemory.record_diagnosis("pet-1", {"plantProfile": first_profile}, {})

        weaker_profile = {
            "plantName": "\u9f9f\u80cc\u7af9",
            "confidence": 0.4,
            "leafShape": "\u5f00\u88c2\u53f6",
            "mainColor": "#225533",
        }
        ChatMemory.record_diagnosis("pet-1", {"plantProfile": weaker_profile}, {})

        profile = ChatMemory.get_plant_profile("pet-1")
        self.assertEqual(profile["plantName"], "\u7eff\u841d")
        self.assertEqual(profile["confidence"], 0.72)
        self.assertEqual(profile["leafShape"], "\u5fc3\u5f62\u53f6")

    def test_higher_confidence_updates_profile(self):
        ChatMemory.record_plant_profile("pet-1", {
            "plantName": "\u7eff\u841d",
            "confidence": 0.6,
            "leafShape": "\u53f6\u5f62\u4e0d\u6e05",
        })

        ChatMemory.record_diagnosis("pet-1", {
            "plantProfile": {
                "plantName": "\u7eff\u841d",
                "confidence": 0.88,
                "leafShape": "\u5fc3\u5f62\u53f6",
            }
        }, {})

        profile = ChatMemory.get_plant_profile("pet-1")
        self.assertEqual(profile["confidence"], 0.88)
        self.assertEqual(profile["leafShape"], "\u5fc3\u5f62\u53f6")

    def test_confirmed_species_name_can_replace_uncertain_name(self):
        ChatMemory.record_plant_profile("pet-1", {
            "plantName": "\u7eff\u841d\uff08\u63a8\u6d4b\uff09",
            "confidence": 0.65,
        })

        ChatMemory.record_diagnosis("pet-1", {
            "plantProfile": {
                "plantName": "\u7eff\u841d",
                "confidence": 0.65,
            }
        }, {})

        profile = ChatMemory.get_plant_profile("pet-1")
        self.assertEqual(profile["plantName"], "\u7eff\u841d")
        self.assertIn("lastConfirmedAt", profile)

    def test_care_action_updates_care_history_and_profile_timestamp(self):
        ChatMemory.record_plant_profile("pet-1", {
            "plantName": "\u7eff\u841d",
            "confidence": 0.8,
        })

        result = ChatMemory.record_care_action(
            "pet-1",
            "watered",
            note="soil dry",
            occurred_at="2026-05-23T10:00:00Z",
        )

        data = ChatMemory.load("pet-1")
        self.assertEqual(result["record"]["action"], "water")
        self.assertEqual(data["care_history"][0]["note"], "soil dry")
        self.assertEqual(data["plant_profile"]["lastWateredAt"], "2026-05-23T10:00:00Z")
        self.assertEqual(data["plant_profile"]["lastCareActionAt"], "2026-05-23T10:00:00Z")

    def test_state_sync_uses_pet_uuid_and_memory_profile_as_source(self):
        from desktop_api import _sync_plant_profile_from_memory

        ChatMemory.record_plant_profile("pet-1", {
            "plantName": "\u7eff\u841d",
            "confidence": 0.9,
        })

        synced = _sync_plant_profile_from_memory({
            "petId": "greenie",
            "petUuid": "pet-1",
            "plantProfile": {
                "plantName": "\u9f9f\u80cc\u7af9",
                "confidence": 0.3,
            },
        })

        self.assertEqual(synced["plantProfile"]["plantName"], "\u7eff\u841d")
        self.assertEqual(synced["plantProfile"]["confidence"], 0.9)


if __name__ == "__main__":
    unittest.main()
