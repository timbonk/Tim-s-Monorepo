'use client';

import { useState, useEffect } from 'react';
import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { Textarea } from '@/components/ui/textarea';
import { AlertCircle } from 'lucide-react';
import { TextContainer } from '@/components/containers/TextContainer';
import { Heading5, Body } from '@/components/typography/brand';

interface PolicyQuestion {
  id: string;
  question: string;
  answer?: string;
  status: 'pending' | 'answered' | 'approved';
}

const PolicyQuestions = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const [questions, setQuestions] = useState<PolicyQuestion[]>([]);
  const [answers, setAnswers] = useState<Record<string, string>>({});

  // Add this function at the top of the component, before the useEffect
  const addSampleQuestions = () => {
    const sampleQuestions: PolicyQuestion[] = [
      {
        id: 'q1',
        question:
          'In your rules, its mentioned that Bitcoin trades settle in 30 minutes, but your new changes say that they settle in 15 minutes. Should I update the rules to reflect this?',
        status: 'pending',
      },
    ];

    return sampleQuestions;
  };

  // Modify the useEffect to use sample questions
  useEffect(() => {
    // For demonstration, use sample questions
    const sampleQuestions = addSampleQuestions();
    setQuestions(sampleQuestions);

    // Initialize answers from existing data
    const initialAnswers: Record<string, string> = {};
    sampleQuestions.forEach((q: PolicyQuestion) => {
      if (q.answer) {
        initialAnswers[q.id] = q.answer;
      }
    });
    setAnswers(initialAnswers);

    // Comment out the original code for now
    /*
    if (selectedAgent?.policy_questions) {
      try {
        // Create default questions if none exist
        if (!selectedAgent.policy_questions || selectedAgent.policy_questions.length === 0) {
          setQuestions([]);
          return;
        }
        
        // Transform the incoming data to match our PolicyQuestion interface
        const formattedQuestions: PolicyQuestion[] = selectedAgent.policy_questions.map((q: any, index: number) => ({
          id: q.id || `question-${index}`,
          question: q.question || "Missing question",
          answer: q.answer || '',
          status: q.status || 'pending'
        }));
        
        setQuestions(formattedQuestions);
        
        // Initialize answers from existing data
        const initialAnswers: Record<string, string> = {};
        formattedQuestions.forEach((q: PolicyQuestion) => {
          if (q.answer) {
            initialAnswers[q.id] = q.answer;
          }
        });
        setAnswers(initialAnswers);
      } catch (error) {
        console.error("Error processing policy questions:", error);
        setQuestions([]);
      }
    } else {
      setQuestions([]);
    }
    */
  }, []); // Remove the dependency array to only run once

  // Handle answer changes
  const handleAnswerChange = (id: string, value: string) => {
    setAnswers((prev) => ({
      ...prev,
      [id]: value,
    }));

    // Auto-save the answer as the user types
    const updatedQuestions = questions.map((q) =>
      q.id === id
        ? {
            ...q,
            answer: value,
            status: value.trim() ? ('answered' as const) : ('pending' as const),
          }
        : q,
    );

    setQuestions(updatedQuestions);

    // Update the agent
    setSelectedAgent((prev: any) => {
      if (!prev) return prev;
      return {
        ...prev,
        policy_questions: updatedQuestions,
      };
    });
  };

  // If there are no questions, show a message
  if (!questions.length) {
    return (
      <div className="flex flex-col items-center justify-center h-full p-8">
        <AlertCircle className="h-12 w-12 text-muted-foreground mb-4" />
        <h2 className="text-xl font-semibold mb-2">No Policy Questions</h2>
        <p className="text-center text-muted-foreground">
          There are no policy questions that need to be answered at this time.
        </p>
      </div>
    );
  }

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5
        isBorder={true}
        subheader={"Required: Answer policy questions to guide your agent's policy behavior"}
      >
        Policy Questions
      </Heading5>

      <div className="space-y-12">
        {questions.map((question) => (
          <div key={question.id} className="mb-6">
            <div className="flex items-start gap-2 mb-2">
              <Body className="font-medium">{question.question}</Body>
            </div>
            <Textarea
              placeholder="Type your answer here..."
              value={answers[question.id] || ''}
              onChange={(e) => handleAnswerChange(question.id, e.target.value)}
              disabled={question.status === 'approved'}
              className="min-h-[200px] w-full mt-2"
            />
          </div>
        ))}
      </div>
    </TextContainer>
  );
};

export default PolicyQuestions;
