"""Every tunable in one place. Constants only: no logic, no paths, no credentials."""

# Models and paths are deployment choices and live in Config; the numbers below are the design.
CHUNK_SIZE = 420                 # splitter window in characters
CHUNK_OVERLAP = 60               # characters shared by neighbouring chunks
VECTOR_K = 5                     # candidates the vector store returns per query
BM25_K = 5                       # candidates the keyword retriever returns per query
FUSE_N = 5                       # fused chunks that reach the grader
RRF_C = 60                       # rank-gap constant; higher trusts list membership more
VECTOR_WEIGHT = 0.7              # vector list share in the fused score
BM25_WEIGHT = 0.3                # keyword list share in the fused score
GUARANTEE_TOP1 = True            # a retriever's own first result keeps a slot, when it found one
RELEVANCE_MIN = 0.30             # grader score a chunk needs to be kept

KEEP_LAST_USER_MESSAGES = 4      # the last four messages, each with the answer it got
SUMMARY_TRIGGER = 4              # summarize once the conversation holds more than this many

# The free tier budgets output tokens per minute, so an uncapped request is over budget on its own.
# The grader is at 256 by his decision, to test whether it truncates.
# The router answers two short fields and never truncated at 256; 512 keeps the same headroom as the rest.
MAX_TOKENS = {"route": 512, "rewrite": 256, "grade": 256, "verify": 256, "sql": 256, "generate": 512}
MODEL_TEMPERATURE = 0            # every step is extraction or grounded writing, so no sampling
MODEL_MAX_RETRIES = 3            # a rate-limited call is retried by the client, not by the node

SNIPPET_CHARS = 160              # characters of a chunk shown in a citation
SUMMARY_MAX_WORDS = 120          # length cap the summarizer is told to respect
CATALOG_SAMPLE_ROWS = 3          # sample rows the router sees when it picks a route
SQL_ROW_LIMIT = 100              # rows a generated query may return
CHROMA_COLLECTION = "chunks"     # collection name inside the vector store

CONFIDENCE_RELEVANCE_WEIGHT = 0.65   # confidence is mostly how relevant the kept chunks were
CONFIDENCE_CITATION_WEIGHT = 0.35    # and partly how much of the answer is actually cited
CONFIDENCE_HIGH = 0.70               # label thresholds
CONFIDENCE_MEDIUM = 0.45
