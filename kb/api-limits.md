# API access and rate limits

The Quillnote API is available on Plus and Team. The Free plan has no API access.

## Rate limits
- Plus: 60 requests per minute per API token.
- Team: 300 requests per minute per API token.

When you exceed the limit, the API returns HTTP 429 Too Many Requests with a Retry-After header. Wait the number of seconds in Retry-After before you retry.

## Tokens
Create API tokens in Settings > Developer. A token has the same access as the user who created it. Revoke a token there if it leaks.
