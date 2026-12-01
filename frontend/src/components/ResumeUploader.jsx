import React, { useRef, useState } from 'react';

const ResumeUploader = ({ onUpload, isLoading, accept = '.pdf,.txt', title, hint }) => {
  const fileInputRef = useRef(null);
  const [fileInfo, setFileInfo] = useState(null);

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      const okType = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.txt') || file.name.toLowerCase().endsWith('.pdf');
      if (!okType) {
        alert('Please upload a PDF or TXT file.');
        return;
      }
      if (file.size > 10 * 1024 * 1024) {
        alert('File is too large. Please upload a file under 10MB.');
        return;
      }
      setFileInfo({
        name: file.name,
        size: (file.size / 1024).toFixed(1) + ' KB'
      });
      onUpload(file);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    const file = e.dataTransfer.files[0];
    if (file) {
      const okType = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.txt') || file.name.toLowerCase().endsWith('.pdf');
      if (!okType) {
        alert('Please upload a PDF or TXT file.');
        return;
      }
      if (file.size > 10 * 1024 * 1024) {
        alert('File is too large. Please upload a file under 10MB.');
        return;
      }
      setFileInfo({
        name: file.name,
        size: (file.size / 1024).toFixed(1) + ' KB'
      });
      onUpload(file);
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
  };

  return (
    <div
      className="rounded-2xl border border-dashed border-gray-700 bg-secondary/40 p-12 text-center transition-colors hover:border-foreground hover:bg-secondary"
      onDrop={handleDrop}
      onDragOver={handleDragOver}
    >
      <div className="flex flex-col items-center gap-4">
        <div className="rounded-full border border-border bg-card p-4">
          <svg className="size-12 text-muted-foreground" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
          </svg>
        </div>
        <div>
          <p className="text-lg font-medium text-foreground">{title || 'Drop a PDF or TXT file here'}</p>
          <p className="mt-1 text-sm text-muted-foreground">or click to browse files</p>
          <p className="mt-1 text-xs text-muted-foreground">{hint || 'PDF or TXT • Max 10MB'}</p>
          <p className="mt-2 text-xs text-gray-1100">Parsed by the Python LLM service</p>
        </div>
        
        {fileInfo && (
          <div className="mt-2 rounded-lg border border-border bg-card px-4 py-2 text-sm text-foreground">
            <span className="font-medium">{fileInfo.name}</span>
            <span className="ml-2 text-muted-foreground">({fileInfo.size})</span>
          </div>
        )}

        <input 
          ref={fileInputRef}
          type="file" 
          accept={accept}
          onChange={handleFileChange}
          className="hidden"
        />
        
        <button
          onClick={() => fileInputRef.current.click()}
          disabled={isLoading}
          className="btn-type mt-2 flex items-center gap-2 rounded-2xl border border-transparent bg-primary px-6 py-2.5 font-medium text-primary-foreground transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isLoading ? (
            <>
              <svg className="animate-spin h-4 w-4" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
              </svg>
              Processing...
            </>
          ) : (
            'Choose file'
          )}
        </button>
      </div>
    </div>
  );
};

export default ResumeUploader;