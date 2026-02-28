import { useRef, useState } from "react";
import { Upload, FileText } from "lucide-react";
import { uploadDocument } from "../api/client";

interface Props {
  kbName: string;
  onUploaded: () => void;
}

export default function FileUpload({ kbName, onUploaded }: Props) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [startPage, setStartPage] = useState("");
  const [endPage, setEndPage] = useState("");
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState("");

  const isPdf = file?.name.toLowerCase().endsWith(".pdf");

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setMessage("");
    try {
      const sp = startPage ? parseInt(startPage, 10) : undefined;
      const ep = endPage ? parseInt(endPage, 10) : undefined;
      const res = await uploadDocument(kbName, file, sp, ep);
      setMessage(`成功: ${res.message}`);
      setFile(null);
      setStartPage("");
      setEndPage("");
      if (fileRef.current) fileRef.current.value = "";
      onUploaded();
    } catch (e: any) {
      setMessage(`错误: ${e.message}`);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="file-upload">
      <div className="upload-area">
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.html,.htm"
          onChange={(e) => setFile(e.target.files?.[0] || null)}
          id={`file-${kbName}`}
          hidden
        />
        <label htmlFor={`file-${kbName}`} className="upload-label">
          <Upload size={16} />
          <span>{file ? file.name : "选择 PDF / HTML 文件"}</span>
        </label>
      </div>

      {/* Page range (PDF only) */}
      {isPdf && (
        <div className="page-range">
          <FileText size={14} />
          <span>页码范围:</span>
          <input
            type="number"
            min={1}
            placeholder="起始页"
            value={startPage}
            onChange={(e) => setStartPage(e.target.value)}
          />
          <span>-</span>
          <input
            type="number"
            min={1}
            placeholder="结束页"
            value={endPage}
            onChange={(e) => setEndPage(e.target.value)}
          />
        </div>
      )}

      <button
        className="btn btn-primary"
        onClick={handleUpload}
        disabled={!file || uploading}
      >
        {uploading ? "上传中..." : "上传到知识库"}
      </button>

      {message && (
        <div
          className={`upload-message ${message.startsWith("错误") ? "error" : "success"}`}
        >
          {message}
        </div>
      )}
    </div>
  );
}
