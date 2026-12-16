"use client";

import React, { useState, useEffect, useRef } from "react";
import type { AxiosError } from "axios";
import {
  AlertCircle,
  CheckCircle2,
  FileCheck,
  FileUp,
  Loader2,
  RefreshCw,
  Upload,
  X,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/axios";
import ImportDialog from "./ImportDialog";
import { getErrorMessage } from "@/lib/error";
import type {
  AnswerKeyImport,
  MatchedAnswer,
} from "@/types/answer-key-import";
import type { Question } from "@/types/question";
import { AnswerKeyImportReview } from "./AnswerKeyImportReview";

interface AnswerKeyImportModalProps {
  isOpen: boolean;
  onClose: () => void;
  examId: string;
  examQuestions: Question[];
  onSuccess: () => void;
}

type ModalStep = "UPLOAD" | "PROCESSING" | "REVIEW" | "SUCCESS";

const numberedPdf = process.env.NEXT_PUBLIC_NUMBERED_PDF_IMPORTS === "true";
const MAX_FILE_SIZE_MB = numberedPdf ? 3 : 15;
const ALLOWED_MIME_TYPES = ["application/pdf", "image/png", "image/jpeg"];

export function AnswerKeyImportModal({
  isOpen,
  onClose,
  examId,
  examQuestions,
  onSuccess,
}: AnswerKeyImportModalProps) {
  const [step, setStep] = useState<ModalStep>("UPLOAD");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const [activeImportId, setActiveImportId] = useState<string | null>(null);
  const [importData, setImportData] = useState<AnswerKeyImport | null>(null);

  const [isSaving, setIsSaving] = useState(false);
  const [isConfirming, setIsConfirming] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [updatedCount, setUpdatedCount] = useState<number>(0);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const pollIntervalRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    if (isOpen) {
      setStep("UPLOAD");
      setSelectedFile(null);
      setUploadError(null);
      setActiveImportId(null);
      setImportData(null);
      setActionError(null);
      setUpdatedCount(0);
    } else {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
        pollIntervalRef.current = null;
      }
    }
  }, [isOpen]);

  useEffect(() => {
    return () => {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
      }
    };
  }, []);

  if (!isOpen) return null;

  const handleFileChange = (file: File | undefined) => {
    setUploadError(null);
    if (!file) return;

    if (file.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
      setUploadError(`File exceeds maximum size of ${MAX_FILE_SIZE_MB} MB.`);
      return;
    }

    if (numberedPdf && (file.type !== "application/pdf" || !/\.pdf$/i.test(file.name))) {
      setUploadError("Choose a PDF with selectable text. Scans and photos are unsupported.");
      return;
    }
    const isAllowedType = ALLOWED_MIME_TYPES.includes(file.type);
    const hasAllowedExt = /\.(pdf|png|jpg|jpeg)$/i.test(file.name);

    if (!isAllowedType && !hasAllowedExt) {
      setUploadError("Only PDF, PNG, JPG, or JPEG files are supported.");
      return;
    }

    setSelectedFile(file);
  };

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileChange(e.dataTransfer.files[0]);
    }
  };

  const startPolling = (importId: string) => {
    if (pollIntervalRef.current) {
      clearInterval(pollIntervalRef.current);
    }

    const poll = async () => {
      try {
        const res = await api.get<AnswerKeyImport>(
          `/api/v1/answer-key-imports/${importId}`
        );
        const data = res.data;
        setImportData(data);

        if (data.status === "NEEDS_REVIEW") {
          if (pollIntervalRef.current) {
            clearInterval(pollIntervalRef.current);
            pollIntervalRef.current = null;
          }
          setStep("REVIEW");
        } else if (data.status === "FAILED") {
          if (pollIntervalRef.current) {
            clearInterval(pollIntervalRef.current);
            pollIntervalRef.current = null;
          }
          setUploadError(
            data.errorMessage ||
              "AI answer key extraction failed. Please try a clearer document or digital PDF."
          );
          setStep("UPLOAD");
        }
      } catch (err) {
        console.error("Failed to poll answer key import status:", err);
      }
    };

    pollIntervalRef.current = setInterval(poll, 2000);
    poll();
  };

  const handleUploadSubmit = async () => {
    if (!selectedFile) return;

    setUploadError(null);
    setStep("PROCESSING");

    const formData = new FormData();
    formData.append("file", selectedFile);

    try {
      const res = await api.post<AnswerKeyImport>(
        `/api/v1/exams/${examId}/answer-key-imports`,
        formData,
        {
          headers: {
            "Content-Type": "multipart/form-data",
          },
        }
      );

      const importId = res.data.id;
      setActiveImportId(importId);
      setImportData(res.data);
      startPolling(importId);
    } catch (err: unknown) {
      const axiosErr = err as AxiosError<{
        detail?: { error?: string; message?: string; importId?: string };
      }>;
      const errorDetail = axiosErr?.response?.data?.detail;
      if (
        errorDetail &&
        typeof errorDetail === "object" &&
        errorDetail.importId
      ) {
        setActiveImportId(errorDetail.importId);
      }
      setUploadError(getErrorMessage(err));
      setStep("UPLOAD");
    }
  };

  const handleRetry = async () => {
    if (!activeImportId) return;
    setUploadError(null);
    setStep("PROCESSING");

    try {
      const res = await api.post<AnswerKeyImport>(
        `/api/v1/answer-key-imports/${activeImportId}/retry`
      );
      setImportData(res.data);
      startPolling(activeImportId);
    } catch (err: unknown) {
      setUploadError(getErrorMessage(err));
      setStep("UPLOAD");
    }
  };

  const handleSaveDraft = async (answers: MatchedAnswer[], title?: string) => {
    if (!activeImportId) return;
    setIsSaving(true);
    setActionError(null);

    try {
      const res = await api.patch<AnswerKeyImport>(
        `/api/v1/answer-key-imports/${activeImportId}`,
        {
          title,
          answers,
        }
      );
      setImportData(res.data);
    } catch (err) {
      setActionError(getErrorMessage(err));
    } finally {
      setIsSaving(false);
    }
  };

  const handleConfirm = async (
    overwriteExisting: boolean,
    answers: MatchedAnswer[]
  ) => {
    if (!activeImportId) return;
    setIsConfirming(true);
    setActionError(null);

    try {
      const res = await api.post<{
        id: string;
        examId: string;
        status: string;
        updatedQuestionsCount: number;
        confirmedAt: string;
      }>(`/api/v1/answer-key-imports/${activeImportId}/confirm`, {
        overwriteExistingAnswers: overwriteExisting,
        answers,
      });

      setUpdatedCount(res.data.updatedQuestionsCount || 0);
      setStep("SUCCESS");
    } catch (err) {
      setActionError(getErrorMessage(err));
    } finally {
      setIsConfirming(false);
    }
  };

  return (
    <ImportDialog label="Import answer key" busy={step === "PROCESSING" || isConfirming} onClose={onClose}>
      <div
        className={`relative w-full bg-card border border-border rounded-2xl shadow-2xl overflow-hidden transition-all duration-300 flex flex-col ${
          step === "REVIEW" ? "max-w-4xl max-h-[90vh]" : "max-w-xl"
        }`}
      >
        {/* Modal Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-border">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-primary/10 text-primary flex items-center justify-center font-bold">
              <FileCheck className="w-4 h-4" />
            </div>
            <div>
              <h3 className="font-semibold text-foreground text-base">
                Import Answer Key & Rubric
              </h3>
              <p className="text-xs text-muted-foreground">
                {numberedPdf ? "Match numbered answers to exam questions" : "Extract and match answers to exam questions"}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            disabled={step === "PROCESSING" || isConfirming}
            className="text-muted-foreground hover:text-muted-foreground p-1 rounded-lg transition-colors disabled:opacity-50"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Body */}
        <div className="p-6 overflow-y-auto">
          {/* ── STEP 1: UPLOAD ────────────────────────────────────────── */}
          {step === "UPLOAD" && (
            <div className="space-y-4">
              <div
                onDragEnter={handleDrag}
                onDragLeave={handleDrag}
                onDragOver={handleDrag}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors ${
                  dragActive
                    ? "border-primary bg-primary/5"
                    : selectedFile
                    ? "border-success/50 bg-success/5"
                    : "border-border hover:border-input bg-muted"
                }`}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept={numberedPdf ? ".pdf,application/pdf" : ".pdf,.png,.jpg,.jpeg"}
                  className="hidden"
                  onChange={(e) => handleFileChange(e.target.files?.[0])}
                />

                <div className="flex flex-col items-center justify-center space-y-2">
                  <div className="p-3 bg-card rounded-full shadow-sm text-muted-foreground">
                    {selectedFile ? (
                      <CheckCircle2 className="w-6 h-6 text-success" />
                    ) : (
                      <Upload className="w-6 h-6 text-primary" />
                    )}
                  </div>
                  <div className="text-sm">
                    {selectedFile ? (
                      <span className="font-semibold text-foreground">
                        {selectedFile.name} ({(selectedFile.size / 1024 / 1024).toFixed(2)} MB)
                      </span>
                    ) : (
                      <>
                        <span className="font-semibold text-primary">
                          Click to upload
                        </span>{" "}
                        <span className="text-muted-foreground">or drag and drop</span>
                      </>
                    )}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {numberedPdf ? "Text PDF only · 3 MB · 12 pages · 100 answers" : "PDF, PNG or JPEG up to 15 MB"}
                  </p>
                </div>
              </div>

              {uploadError && (
                <div className="p-3 bg-danger-soft border border-destructive/30 rounded-lg flex flex-col gap-2 text-xs text-destructive">
                  <div className="flex items-start gap-2">
                    <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                    <span>{uploadError}</span>
                  </div>
                  {activeImportId && (
                    <div className="flex items-center justify-between pt-2 border-t border-destructive/30">
                      <span className="text-xs text-destructive">
                        Uploaded answer key is preserved on server.
                      </span>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={handleRetry}
                        className="text-xs h-7 border-destructive/30 text-destructive hover:bg-danger-soft"
                      >
                        <RefreshCw className="w-3 h-3 mr-1" />
                        Retry Processing
                      </Button>
                    </div>
                  )}
                </div>
              )}

              {numberedPdf && (
                <div className="rounded-lg border p-3 text-sm">
                  <p>Use one answer per line, such as 1. B or 2. Paris. Match the question numbers in the exam.</p>
                  <a className="mt-2 inline-block font-medium underline" href="/samples/answers.pdf" download>
                    Download a sample answer key
                  </a>
                </div>
              )}
              {!numberedPdf && (
                <div className="bg-primary/10 dark:bg-primary/10 border border-primary/50 dark:border-primary/30 rounded-lg p-3 text-xs text-muted-foreground">
                <span className="font-semibold text-primary">
                  How Answer Key Import works:
                </span>
                <ol className="list-decimal list-inside mt-1 space-y-1">
                  <li>Your file is securely stored and analyzed with Cohere AI.</li>
                  <li>Extracted answers are deterministically mapped to existing exam questions.</li>
                  <li>You review, resolve ambiguities, and confirm before any answers are applied.</li>
                </ol>
              </div>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <Button variant="outline" onClick={onClose}>
                  Cancel
                </Button>
                <Button
                  disabled={!selectedFile}
                  onClick={handleUploadSubmit}
                >
                  <FileUp className="w-4 h-4 mr-1.5" />
                  Upload & Analyze
                </Button>
              </div>
            </div>
          )}

          {/* ── STEP 2: PROCESSING ────────────────────────────────────── */}
          {step === "PROCESSING" && (
            <div className="py-12 flex flex-col items-center justify-center space-y-4 text-center">
              <div className="relative">
                <div className="w-16 h-16 rounded-full border-4 border-primary/30 border-t-indigo-600 animate-spin flex items-center justify-center" />
                <FileCheck className="w-6 h-6 text-primary absolute inset-0 m-auto" />
              </div>

              <div className="space-y-1">
                <h4 className="font-semibold text-foreground text-base">
                  Analyzing Answer Key...
                </h4>
                <p className="text-xs text-muted-foreground max-w-sm">
                  {numberedPdf ? "Matching your PDF answers to the exam questions." : "Extracting solutions and rubrics with Cohere and matching them to the exam."}
                </p>
              </div>

              <div className="flex items-center gap-1.5 text-xs text-muted-foreground font-mono">
                <Loader2 className="w-3 h-3 animate-spin" />
                Status: {importData?.status || "PROCESSING"}
              </div>
            </div>
          )}

          {/* ── STEP 3: REVIEW ────────────────────────────────────────── */}
          {step === "REVIEW" && importData && (
            <AnswerKeyImportReview
              importData={importData}
              examQuestions={examQuestions}
              onSaveDraft={handleSaveDraft}
              onConfirm={handleConfirm}
              onCancel={onClose}
              isConfirming={isConfirming}
              isSaving={isSaving}
              error={actionError}
            />
          )}

          {/* ── STEP 4: SUCCESS ───────────────────────────────────────── */}
          {step === "SUCCESS" && (
            <div className="py-8 flex flex-col items-center justify-center space-y-4 text-center">
              <div className="w-12 h-12 rounded-full bg-success/10 text-success flex items-center justify-center">
                <CheckCircle2 className="w-7 h-7" />
              </div>
              <div className="space-y-1">
                <h4 className="font-semibold text-foreground text-lg">
                  Answer Key Successfully Applied!
                </h4>
                <p className="text-xs text-muted-foreground max-w-sm">
                  Successfully updated answer keys, model answers, and rubrics on{" "}
                  <span className="font-semibold text-foreground">
                    {updatedCount} question{updatedCount === 1 ? "" : "s"}
                  </span>.
                </p>
              </div>
              <Button
                onClick={() => {
                  onSuccess();
                  onClose();
                }}
                className="mt-2"
              >
                Done
              </Button>
            </div>
          )}
        </div>
      </div>
    </ImportDialog>
  );
}
