import React, { useState } from 'react';
import ResumeUploader from './components/ResumeUploader';
import ResumeViewer from './components/ResumeViewer';
import { extractTextFromPDF, extractStructuredData, maskPII } from './utils/resumeParser';

function App() {
  const [resumeData, setResumeData] = useState(null);
  const [maskedData, setMaskedData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [fileName, setFileName] = useState('');
  const [step, setStep] = useState('upload');

  const handleFileUpload = async (file) => {
    setIsLoading(true);
    setError(null);
    setFileName(file.name);
    setStep('extracting');
    
    try {
      // Step 1: Extract text from PDF
      const text = await extractTextFromPDF(file);
      
      // Step 2: Use Groq API to structure the data
      setStep('masking');
      const structured = await extractStructuredData(text);
      
      // Step 3: Mask PII
      const masked = maskPII(structured);
      
      setResumeData(structured);
      setMaskedData(masked);
      setStep('complete');
    } catch (err) {
      console.error('Error processing resume:', err);
      setError(err.message || 'Failed to process the resume. Please try again.');
      setStep('upload');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100 py-8 px-4">
      <div className="max-w-5xl mx-auto">
        <header className="text-center mb-10">
          <h1 className="text-4xl font-bold text-slate-800 tracking-tight">
            Resume<span className="text-indigo-600">Masker</span>
          </h1>
          <p className="text-slate-500 mt-2 text-lg">
            Upload a resume to extract structured data with AI
          </p>
          <p className="text-slate-400 text-sm mt-1">
            Powered by Groq API • Automatically masks PII
          </p>
        </header>

        {/* Status indicator */}
        {step !== 'upload' && step !== 'complete' && (
          <div className="mb-6 p-4 bg-indigo-50 border border-indigo-200 rounded-xl">
            <div className="flex items-center gap-3">
              <svg className="animate-spin h-5 w-5 text-indigo-600" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
              </svg>
              <div>
                <p className="font-medium text-indigo-800">
                  {step === 'extracting' ? 'Extracting text from PDF...' : 'Analyzing with Groq AI and masking PII...'}
                </p>
                <p className="text-sm text-indigo-600">
                  {step === 'extracting' ? 'Reading document content' : 'Processing with Groq model'}
                </p>
              </div>
            </div>
          </div>
        )}

        {error && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm">
            <strong>Error:</strong> {error}
          </div>
        )}

        {!resumeData ? (
          <ResumeUploader onUpload={handleFileUpload} isLoading={isLoading} />
        ) : (
          <ResumeViewer 
            data={resumeData}
            maskedData={maskedData}
            fileName={fileName}
            onReset={() => {
              setResumeData(null);
              setMaskedData(null);
              setFileName('');
              setStep('upload');
            }} 
          />
        )}
      </div>
    </div>
  );
}

export default App;