import datetime as dt
from googleapiclient.discovery import build
import config


def get_candidates():
    yt = build("youtube", "v3", developerKey=config.API_KEY)
    if config.SOURCE_MODE == "creative_commons":
        since = (dt.datetime.utcnow() - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        params = dict(part="snippet", type="video", videoLicense="creativeCommon",
                      order="viewCount", publishedAfter=since, regionCode=config.REGION,
                      maxResults=config.MAX_CANDIDATES)
        if config.CATEGORY_ID:
            params["videoCategoryId"] = config.CATEGORY_ID
        items = yt.search().list(**params).execute()["items"]
        return [{"id": i["id"]["videoId"], "title": i["snippet"]["title"],
                 "channel": i["snippet"]["channelTitle"]} for i in items]
    params = dict(part="snippet", chart="mostPopular", regionCode=config.REGION,
                  maxResults=config.MAX_CANDIDATES)
    if config.CATEGORY_ID:
        params["videoCategoryId"] = config.CATEGORY_ID
    items = yt.videos().list(**params).execute()["items"]
    return [{"id": i["id"], "title": i["snippet"]["title"],
             "channel": i["snippet"]["channelTitle"]} for i in items]
