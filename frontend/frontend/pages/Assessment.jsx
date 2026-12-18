import React, { useState, useEffect } from "react";
import { Card, CardHeader, CardTitle, CardContent } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { Badge } from "../components/ui/Badge";
import { Reveal } from "../components/space/Reveal";
import { GraduationCap, Clock } from "lucide-react";
import { getAssessments } from "../api/index";

export default function Assessment() {
  const [assessments, setAssessments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let mounted = true;
    getAssessments()
      .then((data) => {
        if (mounted) setAssessments(Array.isArray(data) ? data : []);
      })
      .catch((err) => {
        if (!mounted) return;
        setAssessments([]);
        setError(err.response?.data?.detail || "Unable to load assessments right now.");
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="space-y-6 p-4">
        <Reveal>
          <h1 className="text-2xl font-bold uppercase tracking-widest text-fg">Assessments</h1>
        </Reveal>
        <Card>
          <CardContent className="space-y-3 p-4">
            <div className="h-2 w-1/3 animate-pulse rounded bg-fg-muted" />
            <div className="h-2 w-full animate-pulse rounded bg-fg-muted" />
            <div className="h-2 w-2/3 animate-pulse rounded bg-fg-muted" />
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-8 p-4">
      <Reveal>
        <div>
          <h1 className="text-2xl font-bold uppercase tracking-widest text-fg">Assessments</h1>
          <p className="mt-1 text-sm text-fg-muted">
            Browse assessments published by your learning administrator.
          </p>
        </div>
      </Reveal>

      <Reveal>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <GraduationCap className="h-4 w-4" />
              Available assessments
              <span className="ml-auto text-xs font-normal text-fg-muted">
                {assessments.length} total
              </span>
            </CardTitle>
          </CardHeader>
          <CardContent>
            {error ? (
              <div role="alert" className="rounded border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">
                {error}
              </div>
            ) : assessments.length === 0 ? (
              <EmptyState
                icon={<Clock className="h-6 w-6 text-fg-muted" />}
                title="No Assessments Published"
                description="There are no assessments available yet. Check back after your administrator publishes one."
              />
            ) : (
              <div className="space-y-3">
                {assessments.map((assessment) => (
                  <div
                    key={assessment.assesment_id}
                    className="flex items-start justify-between gap-4 rounded border border-border bg-bg-elevated p-3"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-bold text-fg">{assessment.title}</p>
                      <p className="mt-1 text-xs text-fg-muted">
                        {assessment.description || "No description provided."}
                      </p>
                    </div>
                    <Badge variant="secondary">Available</Badge>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </Reveal>
    </div>
  );
}
