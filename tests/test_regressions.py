import ast
import pathlib
import tempfile
import threading
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


def parse_module(relative_path):
    path = ROOT / relative_path
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def class_method_source(relative_path, class_name, method_name):
    path = ROOT / relative_path
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text, filename=str(path))
    lines = text.splitlines()

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == method_name:
                    return "\n".join(lines[item.lineno - 1:item.end_lineno])
    raise AssertionError(f"{class_name}.{method_name} not found in {relative_path}")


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
        start_next_source = class_method_source(
            "ui_tabs/tab_channel_research.py",
            "ChannelResearchTab",
            "_start_next_channel_video_fetch",
        )
        worker_run_source = class_method_source(
            "ui_tabs/tab_channel_research.py",
            "FetchChannelVideosThread",
            "run",
        )

        self.assertNotIn("self.fetch_channel_videos_thread.wait()", text)
        self.assertNotIn("extract_channel_id_yt_dlp(", start_next_source)
        self.assertIn("extract_channel_id_yt_dlp(", worker_run_source)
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

    def test_youtube_service_supports_realtime_bypass_for_research_flows(self):
        service_text = (ROOT / "services/api_manager.py").read_text(encoding="utf-8")
        keyword_text = (ROOT / "ui_tabs/tab_keyword_research.py").read_text(encoding="utf-8")
        channel_research_text = (ROOT / "ui_tabs/tab_channel_research.py").read_text(encoding="utf-8")
        channel_analyzer_text = (ROOT / "ui_tabs/tab_channel_analyzer.py").read_text(encoding="utf-8")

        self.assertIn("use_cache=True", service_text)
        self.assertIn("if use_cache:", service_text)
        self.assertIn("use_cache=False", keyword_text)
        self.assertIn("use_cache=False", channel_research_text)
        self.assertIn("use_cache=False", channel_analyzer_text)

    def test_keyword_search_exposes_result_limit_and_quota_estimate(self):
        setup_source = class_method_source(
            "ui_tabs/tab_keyword_research.py",
            "KeywordResearchTab",
            "_setup_ui",
        )
        start_videos_source = class_method_source(
            "ui_tabs/tab_keyword_research.py",
            "KeywordResearchTab",
            "_start_search_videos",
        )
        start_channels_source = class_method_source(
            "ui_tabs/tab_keyword_research.py",
            "KeywordResearchTab",
            "_start_search_channels",
        )

        self.assertIn("self.spin_max_results", setup_source)
        self.assertIn("_estimated_search_quota_units", (ROOT / "ui_tabs/tab_keyword_research.py").read_text(encoding="utf-8"))
        self.assertIn("self._get_requested_max_results()", start_videos_source)
        self.assertIn("self._get_requested_max_results()", start_channels_source)
        self.assertNotIn("max_results = 500", start_videos_source)
        self.assertNotIn("max_results = 500", start_channels_source)

    def test_video_categories_use_rotating_wrapper(self):
        source = class_method_source("main_app.py", "YouTubeToolApp", "load_video_categories")

        self.assertIn("YouTubeService", source)
        self.assertIn("get_video_categories", source)
        self.assertNotIn("videoCategories().list", source)

    def test_channel_analyzer_accepts_raw_channel_ids(self):
        source = class_method_source(
            "ui_tabs/tab_channel_analyzer.py",
            "ChannelAnalyzerRunnable",
            "is_valid_youtube_url",
        )

        self.assertIn("^UC", source)

    def test_subscriber_counts_are_labeled_as_estimated(self):
        keyword_text = (ROOT / "ui_tabs/tab_keyword_research.py").read_text(encoding="utf-8")
        analyzer_text = (ROOT / "ui_tabs/tab_channel_analyzer.py").read_text(encoding="utf-8")

        self.assertIn("Số Sub của Kênh (ước tính)", keyword_text)
        self.assertIn("Số Sub (ước tính)", keyword_text)
        self.assertIn("Người đăng ký (ước tính)", analyzer_text)

    def test_search_threads_dedupe_ids_before_detail_fetch(self):
        video_run = class_method_source(
            "ui_tabs/tab_keyword_research.py",
            "SearchVideosThread",
            "run",
        )
        channel_run = class_method_source(
            "ui_tabs/tab_keyword_research.py",
            "SearchChannelsThread",
            "run",
        )

        self.assertIn("_dedupe_preserve_order(all_video_ids)", video_run)
        self.assertIn("_dedupe_preserve_order(all_channel_ids)", video_run)
        self.assertIn("_dedupe_preserve_order(all_channel_ids)", channel_run)

    def test_suggestions_tab_labels_autocomplete_source(self):
        text = (ROOT / "ui_tabs/tab_suggestions.py").read_text(encoding="utf-8")

        self.assertIn("YouTube autocomplete", text)
        self.assertIn("không dùng YouTube Data API Key", text)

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

    def test_qthread_start_handlers_register_active_worker(self):
        watched_methods = [
            ("ui_tabs/tab_api_key.py", "ApiKeyTab", "_test_api_key"),
            ("ui_tabs/tab_keyword_research.py", "KeywordResearchTab", "_start_search_videos"),
            ("ui_tabs/tab_keyword_research.py", "KeywordResearchTab", "_start_search_channels"),
            ("ui_tabs/tab_suggestions.py", "SuggestionsTab", "_start_fetch_suggestions"),
        ]

        for relative_path, class_name, method_name in watched_methods:
            with self.subTest(method=f"{class_name}.{method_name}"):
                source = class_method_source(relative_path, class_name, method_name)
                self.assertIn("worker_started(", source)
                self.assertNotIn("is_operation_running = True", source)

    def test_channel_analyzer_progress_values_are_integral_and_not_double_counted(self):
        source = class_method_source(
            "ui_tabs/tab_channel_analyzer.py",
            "ChannelAnalyzerRunnable",
            "run",
        )

        self.assertIn("batch_progress = int(", source)
        self.assertIn("fetched_count", source)
        self.assertIn("valid_channel_total", source)
        self.assertNotIn("50 + (i / len(channel_ids)) * 40", source)
        self.assertNotIn("processed / total_urls", source)

    def test_suggestions_autocomplete_uses_https(self):
        text = (ROOT / "ui_tabs/tab_suggestions.py").read_text(encoding="utf-8")

        self.assertIn("https://suggestqueries.google.com/complete/search", text)
        self.assertNotIn("http://suggestqueries.google.com/complete/search", text)

    def test_subtitle_txt_conversion_removes_short_webvtt_timestamps(self):
        from ui_tabs.download_workers import DownloadSubtitlesThread

        with tempfile.TemporaryDirectory() as temp_dir:
            subtitle_path = pathlib.Path(temp_dir) / "sample.vtt"
            txt_path = pathlib.Path(temp_dir) / "sample.txt"
            subtitle_path.write_text(
                "WEBVTT\n\n"
                "00:00.000 --> 00:01.000\n"
                "hello\n\n"
                "00:01.000 --> 00:02.000 align:start position:0%\n"
                "hello\n"
                "world\n",
                encoding="utf-8",
            )
            worker = DownloadSubtitlesThread([], temp_dir, "txt", threading.Event(), set())

            self.assertTrue(worker._convert_subtitle_to_txt(str(subtitle_path), str(txt_path)))
            content = txt_path.read_text(encoding="utf-8")
            self.assertNotIn("-->", content)
            self.assertNotIn("00:00.000", content)
            self.assertIn("hello", content)
            self.assertIn("world", content)

    def test_downloader_accepts_urls_from_other_tabs(self):
        text = (ROOT / "ui_tabs/tab_downloader.py").read_text(encoding="utf-8")

        self.assertIn("def add_urls_from_external_source", text)
        self.assertIn("self.url_text_edit.setPlainText", text)
        self.assertIn("added_urls", text)
        self.assertIn("duplicate_count", text)

    def test_main_window_routes_video_urls_to_downloader(self):
        text = (ROOT / "main_app.py").read_text(encoding="utf-8")

        self.assertIn("def send_urls_to_downloader", text)
        self.assertIn("self.downloader_tab.add_urls_from_external_source", text)
        self.assertIn("self.tabs.setCurrentWidget(self.downloader_tab)", text)

    def test_keyword_and_channel_tabs_can_push_urls_to_downloader(self):
        keyword_text = (ROOT / "ui_tabs/tab_keyword_research.py").read_text(encoding="utf-8")
        channel_text = (ROOT / "ui_tabs/tab_channel_research.py").read_text(encoding="utf-8")

        self.assertIn("btn_send_selected_to_downloader", keyword_text)
        self.assertIn("btn_send_all_to_downloader", keyword_text)
        self.assertIn("_collect_displayed_video_urls", keyword_text)
        self.assertIn("_send_selected_video_urls_to_downloader", keyword_text)
        self.assertIn("self.main_window.send_urls_to_downloader", keyword_text)

        self.assertIn("btn_send_selected_to_downloader", channel_text)
        self.assertIn("btn_send_all_to_downloader", channel_text)
        self.assertIn("_collect_displayed_video_urls", channel_text)
        self.assertIn("_send_selected_video_urls_to_downloader", channel_text)
        self.assertIn("self.main_window.send_urls_to_downloader", channel_text)


if __name__ == "__main__":
    unittest.main()
