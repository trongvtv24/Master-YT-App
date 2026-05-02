import ast
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


def parse_module(relative_path):
    path = ROOT / relative_path
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


class RegressionChecks(unittest.TestCase):
    def test_youtube_service_wrapper_calls_use_keyword_arguments(self):
        tree = parse_module("ui_tabs/tab_keyword_research.py")
        watched_methods = {"search_videos", "get_channel_details"}

        bad_calls = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in watched_methods and node.args:
                    bad_calls.append((node.lineno, node.func.attr, len(node.args)))

        self.assertEqual([], bad_calls)

    def test_region_map_uses_configured_keys(self):
        text = (ROOT / "ui_tabs/tab_keyword_research.py").read_text(encoding="utf-8")
        suggestions_text = (ROOT / "ui_tabs/tab_suggestions.py").read_text(encoding="utf-8")

        self.assertNotIn('.get("code")', text)
        self.assertNotIn('.get("lang")', text)
        self.assertNotIn('.get("code")', suggestions_text)
        self.assertNotIn('.get("lang")', suggestions_text)
        self.assertIn('.get("region_code")', text)
        self.assertIn('.get("region_code")', suggestions_text)

    def test_channel_research_does_not_block_ui_thread(self):
        text = (ROOT / "ui_tabs/tab_channel_research.py").read_text(encoding="utf-8")

        self.assertNotIn("self.fetch_channel_videos_thread.wait()", text)
        self.assertIn("_start_next_channel_video_fetch", text)

    def test_main_window_cancel_handles_qrunnable_workers(self):
        text = (ROOT / "main_app.py").read_text(encoding="utf-8")

        self.assertIn("hasattr(self.current_active_thread, 'isRunning')", text)
        self.assertIn("hasattr(self.current_active_thread, 'wait')", text)

    def test_download_comments_does_not_shadow_module_logger(self):
        tree = parse_module("ui_tabs/download_workers.py")

        shadow_assignments = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                target_names = [
                    target.id for target in node.targets
                    if isinstance(target, ast.Name)
                ]
                value = node.value
                is_ytdlp_logger = (
                    isinstance(value, ast.Call)
                    and isinstance(value.func, ast.Name)
                    and value.func.id == "YtDlpLogger"
                )
                if "logger" in target_names and is_ytdlp_logger:
                    shadow_assignments.append(node.lineno)

        self.assertEqual([], shadow_assignments)
        text = (ROOT / "ui_tabs/download_workers.py").read_text(encoding="utf-8")
        self.assertIn("ytdlp_logger = YtDlpLogger()", text)

    def test_dependency_lists_cover_runtime_imports(self):
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        build_script = (ROOT / "build_exe.bat").read_text(encoding="utf-8")

        self.assertIn("google-generativeai", requirements)
        self.assertIn("requests", build_script)
        self.assertIn("isodate", build_script)
        self.assertIn("google-generativeai", build_script)

    def test_youtube_service_uses_sqlite_cache(self):
        text = (ROOT / "services/api_manager.py").read_text(encoding="utf-8")

        self.assertIn("from db_cache import get_cache, set_cache", text)
        self.assertIn("cache_key", text)
        self.assertIn("get_cache(cache_key)", text)
        self.assertIn("set_cache(cache_key, response", text)

    def test_db_cache_initializes_schema_at_import(self):
        tree = parse_module("db_cache.py")

        top_level_calls = [
            node.value.func.id
            for node in tree.body
            if (
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name)
            )
        ]

        self.assertIn("init_db", top_level_calls)

    def test_downloader_participates_in_global_operation_lock(self):
        text = (ROOT / "ui_tabs/tab_downloader.py").read_text(encoding="utf-8")

        self.assertIn("self.main_window.set_operation_running_status(True", text)
        self.assertIn("self.main_window.set_operation_running_status(False", text)


if __name__ == "__main__":
    unittest.main()
