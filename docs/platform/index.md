# Using the platform

The entry points below connect you to the CROSS platform. All of them need an account
on the platform; you can register here: [Register User](https://sweet-cross.ch/register).

| You want to … | Use |
| --- | --- |
| read variables, aggregate and label them | [**CrossReader**](../registry/index.md) |
| validate a data bundle and submit it, then follow its processing | [**CrossSubmitter**](../submitter/index.md) |
| publish a snapshot of platform data as a Frictionless Data Package | [**create_data_package**](../release/index.md) |
| manage contracts and submission contracts, or reach any endpoint directly | [**CrossClient**](../client/index.md) |

`CrossReader` and `CrossSubmitter` are the high-level entry points: one for data
consumers, one for data providers. Both stand on a `CrossClient`, the low-level client
that wraps the platform's API endpoints. Reach for the `CrossClient` when you
administer contracts or need an operation the two entry points do not offer.
`create_data_package` fetches the data it releases through a `CrossReader`.

All three are constructed the same way, from your credentials or from an existing
client:

```python
from crosscontract import CrossClient, CrossReader, CrossSubmitter

client = CrossClient(username="me@example.org", password="...")
reader = CrossReader(client=client)
submitter = CrossSubmitter(client=client)
```
