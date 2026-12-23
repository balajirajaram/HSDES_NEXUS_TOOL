import asyncio
import unittest

from app.main import _batch_input_preview, _csv_preview


class _QueryClient:
    async def get_query_records(self, query_id):
        self.query_id = query_id
        return [
            {"hsd_id": "14028481455", "owner": "rbalaji", "co_owner": "", "title": "Kernel panic", "tag": "Cluster/Kernel Panic,Cluster_Content/ras-unified,Cluster_NodeType/lost", "tag_metadata": {"failure_type": "Kernel Panic", "triggering_workload": "ras-unified", "node_state": "lost"}},
            {"hsd_id": "14028481456", "owner": "other", "co_owner": "rbalaji"},
            {"hsd_id": "14028481457", "owner": "other", "co_owner": ""},
            {"hsd_id": "14028481458", "owner": "", "co_owner": ""},
        ]


class TestBatchInputPreview(unittest.TestCase):
    def test_query_url_precedes_article_id_and_filters_owner(self):
        client = _QueryClient()
        result = asyncio.run(_batch_input_preview(
            "https://hsdes.intel.com/appstore/generalapps/#/pages/community/1509078794?queryId=16031669746&articleId=14028550515",
            "rbalaji", client))
        self.assertEqual(client.query_id, "16031669746")
        self.assertEqual(result["interpretation"], "saved_query")
        self.assertTrue(result["article_id_ignored"])
        self.assertEqual(result["all_ids"], ["14028481455", "14028481456"])
        self.assertEqual(result["owner_primary_matches"], 1)
        self.assertEqual(result["owner_co_owner_matches"], 1)
        self.assertEqual(result["owner_excluded"], 1)
        self.assertEqual(result["no_owner_excluded"], 1)

    def test_article_and_resource_urls_resolve_as_single_ids(self):
        client = _QueryClient()
        article = asyncio.run(_batch_input_preview(
            "https://hsdes.intel.com/appstore/generalapps/#/pages/community/1509078794?articleId=14028550515", "", client))
        resource = asyncio.run(_batch_input_preview("https://hsdes.intel.com/resource/14028481455", "", client))
        self.assertEqual(article["all_ids"], ["14028550515"])
        self.assertEqual(resource["all_ids"], ["14028481455"])

    def test_plain_ids_remain_supported(self):
        result = asyncio.run(_batch_input_preview("14028481455, 14028481456, 14028481455", "", _QueryClient()))
        self.assertEqual(result["all_ids"], ["14028481455", "14028481456"])
        self.assertEqual(result["duplicates_removed"], 1)

    def test_real_export_hyperlinks_and_owner_filter_are_server_parsed(self):
        text = (
            '"id","owner","co_owner"\n'
            '"=HYPERLINK(""https://hsdes.intel.com/resource/14028481455"",""14028481455"")","rbalaji",""\n'
            '"=HYPERLINK(""https://hsdes.intel.com/resource/14028481456"",""14028481456"")","other","rbalaji"\n'
            '"=HYPERLINK(""https://hsdes.intel.com/resource/14028481457"",""14028481457"")","other",""\n'
            '"=HYPERLINK(""https://hsdes.intel.com/resource/14028481458"",""14028481458"")","",""\n'
        )
        result = _csv_preview(text, "RBALAJI")
        self.assertEqual(result["id_column"], "id")
        self.assertEqual(result["all_ids"], ["14028481455", "14028481456"])
        self.assertEqual(result["owner_primary_matches"], 1)
        self.assertEqual(result["owner_co_owner_matches"], 1)
        self.assertEqual(result["owner_excluded"], 1)
        self.assertEqual(result["no_owner_excluded"], 1)

    def test_zero_owner_matches_leaves_no_ids(self):
        result = asyncio.run(_batch_input_preview("14028481455, 14028481456", "rbalaji", _QueryClient()))
        self.assertEqual(result["all_ids"], [])
        self.assertEqual(result["no_owner_excluded"], 2)

    def test_preview_retains_structured_records_for_analysis(self):
        result = asyncio.run(_batch_input_preview("https://hsdes.intel.com/community?queryId=16031669746", "rbalaji", _QueryClient()))
        self.assertEqual(result["all_records"][0]["hsd_id"], "14028481455")
        self.assertIn("owner", result["all_records"][0])
        self.assertEqual(result["all_records"][0]["tag_metadata"]["failure_type"], "Kernel Panic")
        self.assertEqual(result["all_records"][0]["failure_type"], "Kernel Panic")
        self.assertEqual(result["all_records"][0]["node_state"], "lost")
        self.assertEqual(result["all_records"][0]["triggering_workload"], "ras-unified")


if __name__ == "__main__":
    unittest.main()