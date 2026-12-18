import React, { useCallback, useEffect, useState } from "react";
import { Card, CardHeader, CardTitle, CardContent } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { EmptyState } from "../components/ui/EmptyState";
import { Badge } from "../components/ui/Badge";
import { Upload, FileText, Trash2, Sparkles } from "lucide-react";
import {
  deleteResume,
  getResume,
  getResumeSuggestions,
  uploadResume,
} from "../api";

const MAX_RESUME_SIZE_BYTES = 10 * 1024 * 1024;

export default function Resume() {
  const [resume, setResume] = useState(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [question, setQuestion] = useState("Review my resume and suggest the most important improvements.");
  const [suggesting, setSuggesting] = useState(false);
  const [suggestions, setSuggestions] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadResume = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getResume();
      setResume(data);
      return true;
    } catch (err) {
      if (err.response?.status === 404) {
        setResume(null);
        return true;
      }
      setError(err.response?.data?.detail || "Unable to load your resume.");
      return false;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    getResume()
      .then((data) => {
        if (active) setResume(data);
      })
      .catch((err) => {
        if (!active) return;
        if (err.response?.status === 404) {
          setResume(null);
        } else {
          setError(err.response?.data?.detail || "Unable to load your resume.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleUpload = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (file.type !== "application/pdf") {
      setError("Please choose a PDF file.");
      setSuccess("");
      return;
    }
    if (file.size > MAX_RESUME_SIZE_BYTES) {
      setError("The PDF must be 10 MB or smaller.");
      setSuccess("");
      return;
    }

    setUploading(true);
    setError("");
    setSuccess("");
    setSuggestions("");
    try {
      await uploadResume(file);
      const refreshed = await loadResume();
      if (refreshed) {
        setSuccess("Resume uploaded successfully.");
      } else {
        setError("Resume uploaded, but its saved details could not be refreshed. Reload the page to check its status.");
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Unable to upload your resume.");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async () => {
    setDeleting(true);
    setError("");
    setSuccess("");
    try {
      await deleteResume();
      setResume(null);
      setSuggestions("");
      setSuccess("Resume deleted successfully.");
    } catch (err) {
      setError(err.response?.data?.detail || "Unable to delete your resume.");
    } finally {
      setDeleting(false);
    }
  };

  const handleSuggestions = async (event) => {
    event.preventDefault();
    const prompt = question.trim();
    if (!prompt) {
      setError("Enter a question about your resume.");
      return;
    }
    if (prompt.length > 4000) {
      setError("Keep your question to 4,000 characters or fewer.");
      return;
    }

    setSuggesting(true);
    setError("");
    setSuggestions("");
    try {
      const result = await getResumeSuggestions(prompt);
      setSuggestions(typeof result === "string" ? result : JSON.stringify(result));
    } catch (err) {
      setError(err.response?.data?.detail || "Unable to generate resume suggestions.");
    } finally {
      setSuggesting(false);
    }
  };

  return (
    <div className="space-y-8 p-4">
      <div>
        <h1 className="text-2xl font-bold uppercase tracking-widest text-fg">Resume</h1>
        <p className="text-sm text-fg-muted mt-1">
          Upload your PDF, manage the saved file, and ask AI for resume feedback.
        </p>
      </div>

      {(error || success) && (
        <div
          role={error ? "alert" : "status"}
          className={`rounded border p-3 text-sm ${error ? "border-destructive text-destructive" : "border-border text-fg"}`}
        >
          {error || success}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-1">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FileText className="h-4 w-4" /> Resume File
            </CardTitle>
          </CardHeader>
          <CardContent className="p-6 space-y-4">
            <div className="flex flex-col items-center justify-center py-8 border-2 border-dashed border-border rounded-lg bg-bg-elevated">
              <Upload className="h-8 w-8 text-fg-muted mb-2" />
              {loading ? (
                <p className="text-sm text-fg-muted">Checking saved resume...</p>
              ) : resume ? (
                <>
                  <p className="text-sm font-medium text-fg break-all px-3 text-center">{resume.file_name}</p>
                  <Badge variant="success" className="mt-2">Uploaded</Badge>
                </>
              ) : (
                <p className="text-sm text-fg-muted">No resume uploaded</p>
              )}
              <label className={`mt-4 cursor-pointer flex items-center gap-2 px-4 py-2 rounded border border-fg text-fg hover:bg-fg hover:text-black transition-colors ${uploading || loading || resume ? "opacity-50 pointer-events-none" : ""}`}>
                <input
                  type="file"
                  accept="application/pdf,.pdf"
                  className="sr-only"
                  onChange={handleUpload}
                  disabled={uploading || loading || Boolean(resume)}
                />
                {uploading ? "Uploading..." : "Choose PDF"}
              </label>
            </div>
            {resume && (
              <Button
                type="button"
                variant="outline"
                className="w-full"
                disabled={deleting || suggesting}
                onClick={handleDelete}
              >
                <Trash2 className="h-4 w-4 mr-2" />
                {deleting ? "Deleting..." : "Delete resume"}
              </Button>
            )}
            <p className="text-xs text-fg-muted">PDF only · Maximum file size 10 MB</p>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-4 w-4" /> AI Suggestions
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {!resume ? (
              <EmptyState
                icon={<FileText className="h-6 w-6 text-fg-muted" />}
                title="Upload a resume first"
                description="Once your PDF is saved, you can ask the AI to review its content."
              />
            ) : (
              <>
                <form onSubmit={handleSuggestions} className="space-y-3">
                  <label htmlFor="resume-question" className="block text-sm font-medium text-fg">
                    What would you like feedback on?
                  </label>
                  <textarea
                    id="resume-question"
                    value={question}
                    onChange={(event) => setQuestion(event.target.value)}
                    maxLength={4000}
                    rows={3}
                    className="w-full rounded-md border border-border bg-bg-elevated p-3 text-sm text-fg"
                    disabled={suggesting || deleting}
                  />
                  <Button type="submit" disabled={suggesting || deleting || !question.trim()}>
                    <Sparkles className="h-4 w-4 mr-2" />
                    {suggesting ? "Generating..." : "Get AI suggestions"}
                  </Button>
                </form>
                {suggestions ? (
                  <div className="rounded-lg border border-border bg-bg-elevated p-4">
                    <h2 className="font-semibold mb-2">Resume feedback</h2>
                    <pre className="whitespace-pre-wrap break-words text-sm font-sans text-fg">{suggestions}</pre>
                  </div>
                ) : (
                  <p className="text-sm text-fg-muted">
                    AI feedback is generated from your saved resume and may take a little while.
                  </p>
                )}
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
