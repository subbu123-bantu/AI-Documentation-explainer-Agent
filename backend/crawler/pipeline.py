from backend.services.embedding_service import process_document

_results = []


class ResultPipeline:
    def process_item(self, item, spider=None):
        data = dict(item)
        _results.append(data)

        try:
            result = process_document(
                url=data["url"],
                title=data.get("title"),
                raw_html=data.get("text", ""),
            )
            data["_processed"] = result
        except Exception as e:
            data["_error"] = str(e)

        return item

    @classmethod
    def get_results(cls):
        return list(_results)

    @classmethod
    def clear(cls):
        _results.clear()
