import * as pdfjsLib from 'pdfjs-dist';
import OpenAI from 'openai';

// Set worker source for PDF.js
pdfjsLib.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url
).toString();

// Initialize OpenAI client for Groq
const getGroqClient = () => {
  const API_KEY = import.meta.env.VITE_GROQ_API_KEY;
  const BASE_URL = import.meta.env.VITE_GROQ_API_URL || 'https://api.groq.com/openai/v1';
  
  if (!API_KEY) {
    throw new Error('Groq API key is missing. Please add VITE_GROQ_API_KEY to your .env file.');
  }

  return new OpenAI({
    apiKey: API_KEY,
    baseURL: BASE_URL,
    dangerouslyAllowBrowser: true // Required for browser usage
  });
};

/**
 * Extract text from PDF file
 */
export const extractTextFromPDF = async (file) => {
  try {
    const arrayBuffer = await file.arrayBuffer();
    const pdf = await pdfjsLib.getDocument({ data: arrayBuffer }).promise;
    
    let fullText = '';
    for (let i = 1; i <= pdf.numPages; i++) {
      const page = await pdf.getPage(i);
      const textContent = await page.getTextContent();
      const pageText = textContent.items.map(item => item.str).join(' ');
      fullText += pageText + '\n\n';
    }
    console.log(fullText)
    
    return fullText.trim();
  } catch (error) {
    console.error('Error parsing PDF:', error);
    throw new Error('Failed to parse the PDF file. Please try again.');
  }
};

/**
 * Extract structured data from resume text using Groq API (OpenAI SDK)
 */
export const extractStructuredData = async (text) => {
  const MODEL = import.meta.env.VITE_GROQ_MODEL || 'openai/gpt-oss-20b';
  
  try {
    const client = getGroqClient();

    const systemPrompt = `You are a resume parsing expert. Always return valid JSON only. Do not include any other text or markdown formatting.`;

    const userPrompt = `Extract structured information from the following resume text and return it as a JSON object.

Resume Text:
"""
${text}
"""

Return a JSON object with this exact structure:
{
  "name": "Full Name",
  "contact": {
    "phone": "Phone number",
    "email": "Email address",
    "location": "Location (City, State/Country)"
  },
  "summary": "Professional summary or objective statement",
  "education": [
    {
      "institution": "School/University name",
      "degree": "Degree earned",
      "location": "Location",
      "period": "Start - End year"
    }
  ],
  "skills": [
    "Skill 1",
    "Skill 2",
    "Skill 3"
  ],
  "experience": [
    {
      "company": "Company name",
      "role": "Job title/role",
      "period": "Start - End year",
      "bullets": ["Achievement 1", "Achievement 2"]
    }
  ],
  "projects": [
    {
      "name": "Project name",
      "tech": "Technologies used",
      "description": "Project description"
    }
  ],
  "awards": [
    "Award 1",
    "Award 2"
  ]
}

If any field is not found, use an empty string for single values, empty array for lists.
Only return valid JSON, no other text.`;

    const response = await client.chat.completions.create({
      model: MODEL,
      messages: [
        {
          role: 'system',
          content: systemPrompt
        },
        {
          role: 'user',
          content: userPrompt
        }
      ],
      temperature: 0.1,
      max_tokens: 4096,
      response_format: { type: "json_object" }
    });

    const jsonString = response.choices[0].message.content;
    
    // Try to parse the JSON directly
    try {
      return JSON.parse(jsonString);
    } catch (parseError) {
      // If parsing fails, try to extract JSON from markdown code blocks
      const jsonMatch = jsonString.match(/```json\s*([\s\S]*?)\s*```/);
      if (jsonMatch) {
        return JSON.parse(jsonMatch[1]);
      }
      throw new Error('Failed to parse JSON response from API');
    }
  } catch (error) {
    console.error('Error with Groq API:', error);
    
    // Try fallback models if the primary fails
    if (error.message.includes('model_not_found')) {
      const fallbackModels = [
        'llama-3.1-70b-versatile',
        'llama-3.1-8b-instant',
        'mixtral-8x7b-32768',
        'gemma2-9b-it'
      ];
      
      for (const fallbackModel of fallbackModels) {
        try {
          console.log(`Trying fallback model: ${fallbackModel}`);
          const client = getGroqClient();
          const response = await client.chat.completions.create({
            model: fallbackModel,
            messages: [
              {
                role: 'system',
                content: `You are a resume parsing expert. Always return valid JSON only.`
              },
              {
                role: 'user',
                content: userPrompt
              }
            ],
            temperature: 0.1,
            max_tokens: 4096,
            response_format: { type: "json_object" }
          });

          const jsonString = response.choices[0].message.content;
          try {
            return JSON.parse(jsonString);
          } catch (parseError) {
            const jsonMatch = jsonString.match(/```json\s*([\s\S]*?)\s*```/);
            if (jsonMatch) {
              return JSON.parse(jsonMatch[1]);
            }
            throw parseError;
          }
        } catch (fallbackError) {
          console.log(`Fallback model ${fallbackModel} failed:`, fallbackError.message);
          continue;
        }
      }
    }
    
    throw new Error(`Failed to parse resume: ${error.message}`);
  }
};

/**
 * Mask sensitive information (PII)
 */
export const maskPII = (data) => {
  const maskedData = JSON.parse(JSON.stringify(data));
  
  // Mask name (keep first and last letter)
  if (maskedData.name && maskedData.name.length > 2) {
    const name = maskedData.name;
    const parts = name.split(' ');
    maskedData.name = parts.map(part => {
      if (part.length > 2) {
        return part[0] + '*'.repeat(part.length - 2) + part[part.length - 1];
      }
      return part;
    }).join(' ');
  }
  
  // Mask email
  if (maskedData.contact?.email) {
    const email = maskedData.contact.email;
    const [local, domain] = email.split('@');
    if (local && local.length > 2) {
      maskedData.contact.email = local[0] + '*'.repeat(local.length - 2) + local[local.length - 1] + '@' + domain;
    } else if (local) {
      maskedData.contact.email = '***@' + domain;
    } else {
      maskedData.contact.email = '***@***';
    }
  }
  
  // Mask phone
  if (maskedData.contact?.phone) {
    const phone = maskedData.contact.phone.replace(/\D/g, '');
    if (phone.length > 4) {
      const last4 = phone.slice(-4);
      const masked = '*'.repeat(Math.min(phone.length - 4, 6)) + last4;
      maskedData.contact.phone = masked;
    } else {
      maskedData.contact.phone = '***-***-****';
    }
  }
  
  return maskedData;
};