import { useState } from "react";
import PageHeader from "../components/PageHeader.jsx";
import { Empty, ErrorNotice, Loading } from "../components/Feedback.jsx";
import { PaperCard } from "../components/SearchResults.jsx";
import { useApi } from "../hooks/useApi.js";
import { api } from "../services/api.js";

export default function ReadingList() {
  const readingList = useApi(api.readingList);
  const [error, setError] = useState(null);

  const remove = async (id) => {
    setError(null);
    try {
      await api.removeSavedPaper(id);
      readingList.reload();
    } catch (requestError) {
      setError(requestError.message);
    }
  };

  return (
    <>
      <PageHeader title="Reading List" subtitle="Papers saved from academic search. Abstracts and metadata only." />
      {error && <div className="mb-4"><ErrorNotice message={error} /></div>}
      {readingList.loading && <Loading />}
      {readingList.error && <ErrorNotice message={readingList.error} onRetry={readingList.reload} />}
      {readingList.data?.papers.length === 0 && <Empty>No saved papers yet. Save papers from Academic Search.</Empty>}
      {readingList.data?.papers.length > 0 && (
        <div className="space-y-3">
          {readingList.data.papers.map((entry) => (
            <PaperCard key={entry.id} paper={entry.paper} onRemove={() => remove(entry.id)} />
          ))}
        </div>
      )}
    </>
  );
}
