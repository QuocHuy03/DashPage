/**
 * Editor bai viet WYSIWYG (F-G-03) — TinyMCE TU HOST, dong goi qua Vite.
 *
 * - Khong goi CDN tiny.cloud, khong can API key: licenseKey "gpl" giong ban goc.
 * - Dan / keo anh vao -> tu upload qua POST /api/upload, chen URL that (khong de
 *   base64 trong bai — WordPress va Facebook khong doc duoc anh base64).
 * - Nut "Chèn nhiều ảnh": chon nhieu file, upload LAN LUOT roi chen vao cho con tro.
 * - Noi dung ra la HTML; backend loc lai bang whitelist (services/content_html.py),
 *   khong tin HTML tu day.
 *
 * File nay nang (~1MB TinyMCE) nen man Bai viet import bang React.lazy.
 */
import { useTheme } from "next-themes"
import { Editor } from "@tinymce/tinymce-react"
import { toast } from "sonner"

import "tinymce/tinymce"
import "tinymce/models/dom"
import "tinymce/themes/silver"
import "tinymce/icons/default"
import "tinymce/skins/ui/oxide/skin.js"
import "tinymce/skins/ui/oxide/content.js"
import "tinymce/skins/ui/oxide-dark/skin.js"
import "tinymce/skins/ui/oxide-dark/content.js"
import "tinymce/skins/content/default/content.js"
import "tinymce/skins/content/dark/content.js"
import "tinymce/plugins/autolink"
import "tinymce/plugins/code"
import "tinymce/plugins/fullscreen"
import "tinymce/plugins/image"
import "tinymce/plugins/link"
import "tinymce/plugins/lists"
import "tinymce/plugins/table"
import "tinymce/plugins/wordcount"

import { errMessage } from "@/lib/api"
import { ds } from "@/lib/data-source"

/** Upload mot file anh, tra URL. Loi thi nem Error co thong diep tieng Viet tu server. */
async function uploadImage(file: Blob, name: string): Promise<string> {
  const res = await ds.upload(file, name)
  return res.url
}

export interface RichEditorProps {
  value: string
  onChange: (html: string) => void
  height?: number
}

export default function RichEditor({ value, onChange, height = 420 }: RichEditorProps) {
  const { resolvedTheme } = useTheme()
  const dark = resolvedTheme === "dark"

  return (
    <Editor
      // Doi theme phai dung lai editor: TinyMCE chi doc skin luc khoi tao.
      key={dark ? "dark" : "light"}
      licenseKey="gpl"
      value={value}
      onEditorChange={(html) => onChange(html)}
      init={{
        height,
        menubar: false,
        branding: false,
        promotion: false,
        skin: dark ? "oxide-dark" : "oxide",
        content_css: dark ? "dark" : "default",
        plugins: "autolink lists link image table code fullscreen wordcount",
        toolbar:
          "undo redo | blocks | bold italic underline | bullist numlist blockquote | " +
          "link image multiimage table | alignleft aligncenter alignright | code fullscreen",
        block_formats: "Đoạn=p; Tiêu đề 2=h2; Tiêu đề 3=h3; Tiêu đề 4=h4",
        // Giu nguyen URL da chen (/api/media/...). Backend doi sang link tuyet doi khi
        // day len WordPress.
        convert_urls: false,
        image_caption: true,
        image_dimensions: false,
        paste_data_images: true,
        automatic_uploads: true,
        images_file_types: "jpg,jpeg,png,gif,webp",
        images_upload_handler: (blobInfo) =>
          uploadImage(blobInfo.blob(), blobInfo.filename()).catch((e: unknown) => {
            // TinyMCE 6+: reject voi object { message, remove } de go anh hong ra.
            throw { message: errorText(e), remove: true }
          }),
        setup: (editor) => {
          editor.ui.registry.addButton("multiimage", {
            icon: "gallery",
            tooltip: "Chèn nhiều ảnh",
            onAction: () => {
              const input = document.createElement("input")
              input.type = "file"
              input.accept = "image/jpeg,image/png,image/gif,image/webp"
              input.multiple = true
              input.onchange = async () => {
                const files = Array.from(input.files ?? [])
                if (!files.length) return
                const id = toast.loading(`Đang tải ${files.length} ảnh…`)
                let done = 0
                try {
                  // Lan luot, khong song song: giu dung thu tu anh nguoi dung chon.
                  for (const f of files) {
                    const url = await uploadImage(f, f.name)
                    editor.insertContent(
                      `<p><img src="${encodeURI(url)}" alt="${escapeAttr(f.name)}"></p>`,
                    )
                    done += 1
                  }
                  toast.success(`Đã chèn ${done} ảnh.`, { id })
                } catch (e) {
                  toast.error(`Đã chèn ${done}/${files.length} ảnh. ${errorText(e)}`, { id })
                }
              }
              input.click()
            },
          })
        },
      }}
    />
  )
}

function errorText(e: unknown): string {
  return errMessage(e) || "Không tải được ảnh."
}

function escapeAttr(s: string): string {
  return s.replace(/[&"<>]/g, (c) => ({ "&": "&amp;", '"': "&quot;", "<": "&lt;", ">": "&gt;" })[c]!)
}
