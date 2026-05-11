# Sơ Đồ Logic Master-YT-App

Tài liệu này mô tả lại logic chính của ứng dụng theo source hiện tại, sau các chỉnh sửa gần đây về cancel worker, progress, HTTPS suggestions và xử lý subtitle.

## Tổng Quan

```mermaid
flowchart TD
    User["Người dùng"] --> Main["YouTubeToolApp<br/>main_app.py"]

    Main --> Tab1["Tab 1: API Key"]
    Main --> Tab2["Tab 2: Nghiên cứu từ khóa"]
    Main --> Tab3["Tab 3: Gợi ý từ khóa"]
    Main --> Tab4["Tab 4: Downloader"]
    Main --> Tab5["Tab 5: Lấy video của kênh"]
    Main --> Tab6["Tab 6: Phân tích chỉ số kênh"]

    Tab1 --> APIKeyManager["APIKeyManager"]
    Tab2 --> YouTubeService["YouTubeService"]
    Tab5 --> YouTubeService
    Tab6 --> YouTubeService
    Main --> YouTubeCategories["YouTube videoCategories API"]

    YouTubeService --> Cache["SQLite cache<br/>data/cache.db"]
    YouTubeService --> YouTubeAPI["YouTube Data API v3"]

    Tab3 --> SuggestAPI["Google Suggest API<br/>HTTPS"]
    Tab4 --> YtDlp["yt-dlp"]
    Tab5 --> YtDlp
    Tab6 --> YtDlp

    Tab2 --> Excel["Excel export"]
    Tab3 --> Excel
    Tab5 --> Excel
    Tab6 --> Excel
    Tab4 --> CSVTXT["CSV/TXT export"]
```

## Khởi Động App

```mermaid
flowchart TD
    Start["python main_app.py"] --> Log["setup_logging()"]
    Log --> QApplication["Tạo QApplication"]
    QApplication --> Window["YouTubeToolApp.__init__"]

    Window --> Tray["Tạo system tray + menu"]
    Window --> Settings["Đọc QSettings:<br/>theme, youtube_api_key"]
    Window --> InitTabs["_init_ui_components()"]
    InitTabs --> Tabs["Tạo 6 tab chính"]
    Window --> Signals["_connect_tab_signals()"]
    Signals --> ApiSignal["api_key_changed_and_saved -> load_video_categories"]
    Window --> LoadCats["load_video_categories()"]
    LoadCats --> ApplyStyle["apply_styles()"]
    ApplyStyle --> Ready["Status: Sẵn sàng"]
```

## Global Operation, Progress Và Hủy

```mermaid
flowchart TD
    AnyTab["Một tab bắt đầu tác vụ"] --> Worker["Tạo QThread hoặc QRunnable"]
    Worker --> Register["main_window.worker_started(worker, name)"]
    Register --> Lock["is_operation_running = True<br/>current_active_thread = worker"]
    Lock --> Disable["update_button_states()<br/>disable các tab/nút"]
    Lock --> Progress["show_progress_dialog()"]

    Worker --> Signals["Signals:<br/>progress, result, error, finished"]
    Signals --> UI["Update table/status/progress"]

    UserCancel["User bấm Hủy"] --> Cancel["cancel_operation()"]
    Cancel --> Request["current_active_thread.requestInterruption()"]
    Request --> WorkerStop["Worker tự kiểm tra interruption và dừng"]

    Worker --> Finished["finished hoặc task_finished_signal"]
    Finished --> Done["on_worker_thread_finished()<br/>hoặc set_operation_running_status(False)"]
    Done --> Enable["Enable lại UI<br/>ẩn progress dialog"]
```

## Tab 1: API Key

```mermaid
flowchart TD
    Input["Nhập nhiều API key<br/>mỗi dòng một key"] --> Save["Lưu key"]
    Save --> QSettings["Ghi QSettings youtube_api_key"]
    Save --> Emit["Emit api_key_changed_and_saved"]
    Emit --> LoadCats["Main.load_video_categories()"]

    Input --> Test["Kiểm tra key đầu tiên"]
    Test --> Thread["ApiKeyTestThread"]
    Thread --> YouTubeVideos["YouTube videos.list(part=id)"]
    YouTubeVideos --> Result{"Hợp lệ?"}
    Result -->|Có| AutoSave["Tự lưu key nếu khác key cũ"]
    Result -->|Không| ShowError["Hiện lỗi quota/key/API"]
```

## Tab 2: Nghiên Cứu Từ Khóa

```mermaid
flowchart TD
    Search["Bấm Tìm kiếm"] --> Type{"Loại tìm kiếm"}
    Type -->|Video| VideoFlow["SearchVideosThread"]
    Type -->|Kênh| ChannelFlow["SearchChannelsThread"]

    VideoFlow --> SearchVideos["YouTube search.list<br/>type=video"]
    SearchVideos --> VideoIDs["Thu videoId + channelId"]
    VideoIDs --> ChannelDetails["channels.list<br/>snippet,statistics"]
    VideoIDs --> VideoDetails["videos.list<br/>snippet,statistics,contentDetails"]
    VideoDetails --> VideoFilters["Lọc shorts/min duration/category"]
    VideoFilters --> VideoTable["Hiển thị bảng video"]

    ChannelFlow --> SearchChannels["YouTube search.list<br/>type=channel"]
    SearchChannels --> ChannelIDs["Thu channelId"]
    ChannelIDs --> ChannelDetails2["channels.list<br/>snippet,statistics"]
    ChannelDetails2 --> ChannelFilters["Lọc max subscribers/max videos"]
    ChannelFilters --> ChannelTable["Hiển thị bảng kênh"]

    VideoTable --> ResultFilter["Lọc kết quả:<br/>view/sub/comment/ngày"]
    ChannelTable --> ResultFilter
    ResultFilter --> ExportExcel["Xuất Excel"]
    VideoTable --> SendTab4["Gửi URL video đã chọn/toàn bộ sang Tab 4"]
```

## Tab 3: Gợi Ý Từ Khóa

```mermaid
flowchart TD
    Seed["Nhập từ khóa gốc"] --> Region["Chọn quốc gia/ngôn ngữ"]
    Region --> Thread["FetchSuggestionsThread"]
    Thread --> Request["GET https://suggestqueries.google.com/complete/search<br/>client=firefox, ds=yt"]
    Request --> Parse["Parse JSON suggestions"]
    Parse --> List["Hiển thị QListWidget"]
    List --> Export["Xuất Excel"]
```

## Tab 4: Downloader

```mermaid
flowchart TD
    URLs["Nhập URL hoặc nhận URL từ Tab 2/5"] --> Task{"Chọn tác vụ"}

    Task -->|Tải Video/Audio| Media["DownloadMediaThread"]
    Media --> FFmpeg["Check FFmpeg"]
    FFmpeg --> Info["yt-dlp extract_info"]
    Info --> Playlist{"Playlist?"}
    Playlist -->|Có| EachVideo["Duyệt tối đa 50 video"]
    Playlist -->|Không| SingleVideo["Tải 1 video"]
    EachVideo --> Download["yt-dlp download<br/>video/audio"]
    SingleVideo --> Download

    Task -->|Tải Bình luận| Comments["DownloadCommentsThread"]
    Comments --> CommentFetch["yt-dlp getcomments"]
    CommentFetch --> CommentFilter["Lọc uploader/min words/include/exclude/author"]
    CommentFilter --> CommentTable["Bảng bình luận"]
    CommentTable --> CSV["Xuất CSV"]
    CommentTable --> TXT["Xuất TXT"]

    Task -->|Tải Phụ đề| Subs["DownloadSubtitlesThread"]
    Subs --> SubFetch["yt-dlp subtitles/auto subtitles<br/>vi,en"]
    SubFetch --> Convert["Convert VTT/SRT -> TXT<br/>xóa timestamp/html/trùng dòng"]
```

## Tab 5: Lấy Video Của Kênh

```mermaid
flowchart TD
    Input["Nhập URL/ID kênh nhiều dòng"] --> Start["Phân tích Kênh"]
    Start --> Queue["pending_channel_urls"]
    Queue --> Next["_start_next_channel_video_fetch()"]

    Next --> Worker["FetchChannelVideosThread"]
    Worker --> Resolve["extract_channel_id_yt_dlp trong worker"]
    Resolve --> ChannelAPI["channels.list<br/>snippet,contentDetails"]
    ChannelAPI --> Uploads["Lấy uploads playlist id"]
    Uploads --> PlaylistItems["playlistItems.list<br/>lặp page token"]
    PlaylistItems --> VideoIDs["Danh sách videoId"]
    VideoIDs --> VideoDetails["videos.list<br/>snippet,statistics,contentDetails"]
    VideoDetails --> Store["channel_videos_data[channel_name]"]
    Store --> Filter["Lọc view/comment/duration"]
    Filter --> Table["Hiển thị bảng video"]
    Table --> Export["Xuất Excel"]
    Table --> SendTab4["Gửi URL sang Tab 4"]
    Table --> Next
```

## Tab 6: Phân Tích Chỉ Số Kênh

```mermaid
flowchart TD
    URLs["Nhập danh sách URL kênh"] --> Batch["Chia batch 50 URL"]
    Batch --> Runnable["ChannelAnalyzerRunnable<br/>QThreadPool"]
    Runnable --> Validate["Validate URL YouTube"]
    Validate --> Resolve["extract_channel_id_yt_dlp"]
    Resolve --> ChannelsAPI["channels.list<br/>snippet,statistics,topicDetails"]
    ChannelsAPI --> Metrics["Tên, sub, video count,<br/>view count, ngày tạo, quốc gia, category"]
    Metrics --> Table["Hiển thị bảng kết quả"]
    Table --> NextBatch{"Còn batch?"}
    NextBatch -->|Có| Runnable
    NextBatch -->|Không| Export["Xuất Excel + hyperlink URL"]
```

## API/Cache Dùng Chung

```mermaid
flowchart TD
    Caller["Tab 2/5/6 gọi YouTubeService"] --> Wrapper{"Method wrapper"}
    Wrapper --> Search["search_videos"]
    Wrapper --> Video["get_video_details"]
    Wrapper --> Channel["get_channel_details"]
    Wrapper --> Playlist["get_playlist_items"]
    Wrapper --> Comments["get_comment_threads"]

    Search --> Execute["_execute_with_rotation"]
    Video --> Execute
    Channel --> Execute
    Playlist --> Execute
    Comments --> Execute

    Execute --> Key["APIKeyManager.get_current_key()"]
    Execute --> CacheKey["_make_cache_key(resource, params)"]
    CacheKey --> GetCache["get_cache()"]
    GetCache --> CacheHit{"Cache hit?"}
    CacheHit -->|Có| Return["Trả response cached"]
    CacheHit -->|Không| API["Gọi YouTube Data API"]
    API --> Error{"HttpError 403 quota?"}
    Error -->|Có| Rotate["rotate_key() rồi retry"]
    Error -->|Không| SetCache["set_cache(ttl=3600s)"]
    SetCache --> Return
```

## Ghi Chú Theo Code

- `AIService` hiện có trong `ai_service.py`, dùng `google.generativeai` để phân tích comment, nhưng trong UI hiện tại chưa thấy tab nào gọi trực tiếp service này.
- `Tab 4` dùng `yt-dlp`, không dùng YouTube Data API.
- `Tab 2`, `Tab 5`, `Tab 6` dùng API key qua `YouTubeService/APIKeyManager`.
- `Tab 3` không cần API key YouTube Data API, chỉ gọi endpoint autocomplete của Google Suggest.
- Các nút "Gửi sang Tab 4" chỉ gửi URL video, không tự chạy tải.

