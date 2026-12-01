import { useState } from "react"
import { ReadOutlined } from "@ant-design/icons"
import { Button, Drawer } from "antd"

export interface ExplanationSection {
  title: string
  body: string
}

interface Props {
  title: string
  intro: string
  sections: ExplanationSection[]
  footer?: string
  buttonLabel?: string
}

/** 具体功能的按需说明；内容由各功能独立提供，不复用全局操作指南。 */
export function ExplanationDrawer({ title, intro, sections, footer, buttonLabel = "功能说明" }: Props) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button icon={<ReadOutlined />} onClick={() => setOpen(true)} aria-label={`${title}说明`}>{buttonLabel}</Button>
      <Drawer title={`${title} · 说明`} size={640} open={open} onClose={() => setOpen(false)} destroyOnHidden>
        <div className="explanation-drawer">
          <p className="explanation-drawer-intro">{intro}</p>
          <ol>
            {sections.map((section, index) => (
              <li key={section.title}>
                <span>{String(index + 1).padStart(2, "0")}</span>
                <div><h3>{section.title}</h3><p>{section.body}</p></div>
              </li>
            ))}
          </ol>
          {footer && <div className="explanation-drawer-footer"><strong>边界与结果</strong><p>{footer}</p></div>}
        </div>
      </Drawer>
    </>
  )
}
