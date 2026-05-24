import os
import tempfile
import unittest
from unittest.mock import patch

import _paths  # noqa: F401
import pet_factory
from pet_factory import create_pet_manifest, match_demo_asset_family


class PetFactoryTest(unittest.TestCase):
    def test_match_demo_asset_family_is_intentionally_small(self):
        self.assertEqual(match_demo_asset_family("绿萝"), "greenie")
        self.assertEqual(match_demo_asset_family("多肉植物"), "succy")
        self.assertEqual(match_demo_asset_family("龟背竹"), "greenie")

    def test_create_manifest_references_demo_assets_without_copying_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(pet_factory, "GENERATED_PETS_DIR", tmp):
                result = create_pet_manifest(
                    plant_profile={"plantName": "多肉植物", "confidence": 0.9},
                    pet_name="肉肉",
                    personality="活泼",
                    main_color="#88cc99",
                )

                self.assertTrue(result["success"])
                self.assertEqual(result["assetFamily"], "succy")
                self.assertEqual(result["petData"]["fallbackPetId"], "succy")
                self.assertEqual(result["manifest"]["states"]["happy"], "/static/images/pets/pet_succy_happy.gif")
                self.assertTrue(result["manifestUrl"].startswith("/static/generated_pets/"))

                manifest_path = os.path.join(tmp, result["petUuid"], "manifest.json")
                self.assertTrue(os.path.exists(manifest_path))
                self.assertEqual(os.listdir(os.path.dirname(manifest_path)), ["manifest.json"])


if __name__ == "__main__":
    unittest.main()
