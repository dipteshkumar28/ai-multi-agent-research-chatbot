import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { FileText, CheckCircle } from "lucide-react";

export default function ReportView({ report, reviewNotes, query }) {
  return (
    <div className="report-view">
      {/* Report header */}
      <div className="report-header">
        <div className="report-meta">
          <FileText size={16} />
          <span>Research Report</span>
        </div>
        {query && <h2 className="report-query">{query}</h2>}
      </div>

      {/* Report body */}
      <div className="report-body markdown-content">
        <ReactMarkdown remarkPlugins={[remarkGfm]}>
          {report}
        </ReactMarkdown>
      </div>

      {/* Review notes */}
      {reviewNotes && (
        <div className="review-notes">
          <div className="review-header">
            <CheckCircle size={15} />
            <span>Reviewer Agent Notes</span>
          </div>
          <div className="review-body markdown-content">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {reviewNotes}
            </ReactMarkdown>
          </div>
        </div>
      )}
    </div>
  );
}
