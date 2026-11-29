import { useRef, useState } from "react"
import { FileTextOutlined, HighlightOutlined, UploadOutlined } from "@ant-design/icons"
import { Alert, Button, Segmented, Tooltip } from "antd"
import ReactMarkdown from "react-markdown"
import rehypeRaw from "rehype-raw"
import rehypeSanitize, { defaultSchema } from "rehype-sanitize"
import remarkGfm from "remark-gfm"
import { api } from "../api"
import type { ReadmeAnnotationResult, SuiteTaskResult } from "../types"
import { formatDateTime } from "../utils/dateTime"
import { readUtf8File } from "../utils/files"
import { MarkdownDownloadButton } from "./MarkdownDownloadButton"

const sanitizeSchema = {
  ...defaultSchema,
  tagNames: [...(defaultSchema.tagNames || []), "mark"],
  attributes: {
    ...defaultSchema.attributes,
    mark: [
      ["className", /^readme-annotation(?:--(?:focus|warning|issue))?$/],
    ],
  },
}

interface Props {
  batchId: string
  task: SuiteTaskResult
  advisorConfigured: boolean
  advisorModelId: string | null
  advisorOptionId: string
  onGenerated: (result: ReadmeAnnotationResult) => void
}

interface SelectedReadme {
  filename: string
  content: string
}

export function ReadmeAnnotationPanel({
  batchId,
  task,
  advisorConfigured,
  advisorModelId,
  advisorOptionId,
  onGenerated,
}: Props) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [selected, setSelected] = useState<SelectedReadme | null>(null)
  const [view, setView] = useState<"annotated" | "original">("annotated")
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const source = selected?.content || task.readme_annotation_source || ""
  const filename = selected?.filename || task.readme_annotation_filename || ""
  const annotation = task.readme_annotation || ""
  const downloadName = `${(task.readme_annotation_filename || "README").replace(/\.(?:md|markdown)$/i, "")}-annotated.md`

  async function selectFile(file: File | undefined) {
    setError("")
    if (!file) return
    if (!/\.(?:md|markdown)$/i.test(file.name)) {
      setError("请选择 .md 或 .markdown 文件")
      return
    }
    try {
      const content = await readUtf8File(file)
      setSelected({ filename: file.name, content })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "README 读取失败")
    }
  }

  async function generate() {
    if (!source || !filename || !advisorOptionId) return
    setLoading(true)
    setError("")
    try {
      const result = await api.generateReadmeAnnotation(
        batchId,
        task.task_id,
        filename,
        source,
        advisorOptionId,
      )
      onGenerated(result)
      setSelected(null)
      setView("annotated")
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "README 批注生成失败")
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="advice-panel readme-annotation-panel">
      <div className="advice-heading">
        <div>
          <FileTextOutlined />
          <span>
            <strong>README 智能批注</strong>
            <small>原文件只读；模型定位原文并生成独立的加粗、着色与修改建议副本</small>
          </span>
        </div>
        <div className="advice-actions">
          <input
            ref={inputRef}
            className="readme-file-input"
            type="file"
            accept=".md,.markdown,text/markdown"
            aria-label="选择被测 Agent 的 README"
            onChange={(event) => {
              void selectFile(event.target.files?.[0])
              event.target.value = ""
            }}
          />
          <Button icon={<UploadOutlined />} disabled={loading} onClick={() => inputRef.current?.click()}>
            {filename ? "更换 README" : "选择 README"}
          </Button>
          <Tooltip title={advisorConfigured
            ? `使用 ${advisorModelId}；README 与当前任务证据将发送到所选模型端点`
            : "请先配置带 chat 能力的建议模型"}>
            <Button
              type="primary"
              icon={<HighlightOutlined />}
              loading={loading}
              disabled={!advisorConfigured || !source}
              onClick={() => void generate()}
            >
              {annotation ? "重新生成批注" : "生成 README 批注"}
            </Button>
          </Tooltip>
          {annotation && <MarkdownDownloadButton content={annotation} filename={downloadName} />}
        </div>
      </div>

      <div className="readme-source-row">
        <span>{filename ? `当前原文：${filename} · ${source.length.toLocaleString()} 字符` : "请选择这份被测 Agent 对应的 README（UTF-8，最多 100,000 字符）"}</span>
        {annotation && <span>{task.readme_annotation_items?.length || 0} 条批注 · 不参与 Oracle</span>}
      </div>
      {error && <Alert type="error" showIcon title={error} />}

      {annotation ? (
        <>
          <div className="readme-view-toolbar">
            <Segmented
              value={view}
              options={[{ value: "annotated", label: "批注视图" }, { value: "original", label: "原文视图" }]}
              onChange={(value) => setView(value as "annotated" | "original")}
            />
            <span>由 {task.readme_annotation_model} 生成 · {formatDateTime(task.readme_annotation_generated_at)}</span>
          </div>
          <div className="document-view compact advice-content readme-document" tabIndex={0} aria-label={view === "annotated" ? "README 批注副本，可滚动阅读" : "README 原文，可滚动阅读"}>
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              rehypePlugins={[rehypeRaw, [rehypeSanitize, sanitizeSchema]]}
            >
              {view === "annotated" ? annotation : source}
            </ReactMarkdown>
            <small className="advice-meta">独立批注副本 · 原 README 未被覆盖 · 修改建议需人工复核后手动应用</small>
          </div>
        </>
      ) : (
        <p className="advice-empty">选择文件后，点击“生成 README 批注”才会调用模型。生成失败不会改写原文件，也不会改变实验判定。</p>
      )}
    </section>
  )
}
