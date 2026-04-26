export interface Article {
  id: string;
  title: string;
  description: string;
  url: string;
  imageUrl: string | null;
  source: string;
  publishedAt: string;
  categories: string[];
  apiSource: ApiSource;
}

export type ApiSource =
  | "thenewsapi"
  | "newsdata"
  | "currents"
  | "gnews"
  | "mediastack"
  | "rss";

export interface ApiSourceInfo {
  id: ApiSource;
  name: string;
  color: string;
  icon: string;
}

export const API_SOURCES: Record<ApiSource, ApiSourceInfo> = {
  thenewsapi: { id: "thenewsapi", name: "TheNewsAPI", color: "#3B82F6", icon: "📰" },
  newsdata: { id: "newsdata", name: "NewsData.io", color: "#10B981", icon: "📡" },
  currents: { id: "currents", name: "Currents API", color: "#F59E0B", icon: "⚡" },
  gnews: { id: "gnews", name: "GNews", color: "#8B5CF6", icon: "🌐" },
  mediastack: { id: "mediastack", name: "Mediastack", color: "#EF4444", icon: "📻" },
  rss: { id: "rss", name: "RSS Feeds", color: "#F97316", icon: "📡" },
};

export interface Tweet {
  id: string;
  text: string;
  createdAt: string;
  url: string;
  author: {
    name: string;
    username: string;
    profileImageUrl?: string;
  };
  metrics?: {
    likes: number;
    retweets: number;
    replies: number;
  };
  mediaUrl?: string;
}

export interface TweetSearchResponse {
  tweets: Tweet[];
  hashtag: string;
  source: "twitter" | "nitter";
}

export interface AggregatedResponse {
  articles: Article[];
  meta: {
    total: number;
    sourceBreakdown: Record<ApiSource, number>;
    errors: { source: ApiSource; message: string }[];
    fetchedAt: string;
  };
}
