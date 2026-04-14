import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { Progress } from '@/components/ui/progress';
import { toast } from 'sonner';
import { jobsAPI } from '@/lib/api';
import { ArrowLeft, Briefcase, Target, CheckCircle, XCircle, AlertTriangle, LogOut, Trophy } from 'lucide-react';

const JobMatchDetail = ({ user, onLogout }) => {
    const { jobId } = useParams();
    const [job, setJob] = useState(null);
    const [matchAnalysis, setMatchAnalysis] = useState(null);
    const [loading, setLoading] = useState(true);

    // Mock match analysis data - in real app, fetch from /api/jobs/{id}/analysis
    const getMockAnalysis = (jobId) => {
        const mocks = {
            'sample': {
                matchScore: 75,
                skillsMatch: 82,
                experienceMatch: 65,
                requiredSkills: ['Python', 'React', 'SQL', 'Docker'],
                yourSkills: ['Python', 'JavaScript', 'Git'],
                missingSkills: ['React', 'SQL', 'Docker'],
                requiredExperience: '2+ years in full-stack development',
                yourExperience: '1 year internship + volunteer AI summit',
                featuresNeeded: ['Team collaboration', 'Agile methodology', 'API development'],
                tips: ['Highlight your volunteer AI experience with national summit', 'Add React/SQL projects to portfolio', 'Emphasize quick learning in cover letter'],
            },
            'job-001': {
                matchScore: 85,
                skillsMatch: 90,
                experienceMatch: 75,
                requiredSkills: ['JavaScript', 'Node.js', 'MongoDB'],
                yourSkills: ['JavaScript', 'Python'],
                missingSkills: ['Node.js', 'MongoDB'],
                requiredExperience: '1-3 years backend',
                yourExperience: 'Computer science student with volunteer exp',
                featuresNeeded: ['REST APIs', 'Database design'],
                tips: ['Your resume shows responsible/orderly traits - good for team work', 'Add Node.js personal projects'],
            },
            // Add more for other job IDs as needed
        };
        return mocks[jobId] || mocks['sample'];
    };

    useEffect(() => {
        const fetchJob = async () => {
            if (jobId === 'sample') {
                setJob({ id: 'sample', title: 'Sample Software Engineer Role', company: 'Tech Corp' });
                setMatchAnalysis(getMockAnalysis('sample'));
                setLoading(false);
                return;
            }
            try {
                const response = await jobsAPI.get(jobId);
                const jobData = response.data;
                setJob(jobData);
                setMatchAnalysis(getMockAnalysis(jobId));
            } catch (error) {
                toast.error('Job not found');
            } finally {
                setLoading(false);
            }
        };
        fetchJob();
    }, [jobId]);

    if (loading) {
        return (
            <div className="min-h-screen flex items-center justify-center">
                <div className="text-center">
                    <div className="w-16 h-16 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mx-auto mb-4"></div>
                    <p>Analyzing match...</p>
                </div>
            </div>
        );
    }

    if (!job || !matchAnalysis) return null;

    return (
        <div className="min-h-screen bg-gradient-to-br from-indigo-50 via-white to-emerald-50">
            <header className="bg-white/80 backdrop-blur-md border-b border-slate-100 sticky top-0 z-50">
                <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
                    <div className="flex items-center justify-between">
                        <Link to="/dashboard" className="flex items-center gap-2 text-indigo-600 hover:text-indigo-700">
                            <ArrowLeft className="w-5 h-5" />
                            <span>Back to Dashboard</span>
                        </Link>
                        <Button onClick={onLogout} variant="outline" size="sm" className="rounded-full">
                            <LogOut className="w-4 h-4 mr-2" />
                            Logout
                        </Button>
                    </div>
                </div>
            </header>

            <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
                <Card className="overflow-hidden bg-white rounded-3xl shadow-2xl border-0">
                    <CardHeader className="bg-gradient-to-r from-indigo-600 to-emerald-600 text-white p-8">
                        <div className="flex items-start justify-between">
                            <div>
                                <h1 className="text-3xl lg:text-4xl font-bold mb-2">{job.title}</h1>
                                <p className="text-xl opacity-90">{job.company}</p>
                            </div>
                            <div className="text-right">
                                <div className="text-3xl font-bold mb-1">{matchAnalysis.matchScore}%</div>
                                <p className="text-indigo-100">Overall Match</p>
                            </div>
                        </div>
                        <Progress value={matchAnalysis.matchScore} className="mt-4 h-3 bg-white/20" indicatorClassName="bg-white/90 h-3" />
                    </CardHeader>

                    <CardContent className="p-8 space-y-8">
                        {/* Skills Gap */}
                        <div>
                            <CardHeader className="pb-4">
                                <div className="flex items-center gap-3">
                                    <Target className="w-6 h-6 text-indigo-600" />
                                    <CardTitle>Skills Analysis</CardTitle>
                                </div>
                                <CardDescription>Skills match: {matchAnalysis.skillsMatch}%</CardDescription>
                            </CardHeader>
                            <Table>
                                <TableHeader>
                                    <TableRow>
                                        <TableHead>Job Requires</TableHead>
                                        <TableHead>Your Resume</TableHead>
                                        <TableHead>Status</TableHead>
                                    </TableRow>
                                </TableHeader>
                                <TableBody>
                                    {matchAnalysis.requiredSkills.map((skill, idx) => (
                                        <TableRow key={idx}>
                                            <TableCell className="font-medium">{skill}</TableCell>
                                            <TableCell>{matchAnalysis.yourSkills.includes(skill) ? skill : 'Missing'}</TableCell>
                                            <TableCell>
                                                {matchAnalysis.yourSkills.includes(skill) ?
                                                    <Badge variant="default" className="bg-emerald-100 text-emerald-800">Match ✓</Badge> :
                                                    <Badge variant="destructive" className="bg-red-100 text-red-800">Gap ✗</Badge>
                                                }
                                            </TableCell>
                                        </TableRow>
                                    ))}
                                </TableBody>
                            </Table>
                        </div>

                        {/* Experience */}
                        <div>
                            <CardHeader className="pb-4">
                                <div className="flex items-center gap-3">
                                    <Briefcase className="w-6 h-6 text-indigo-600" />
                                    <CardTitle>Experience Match</CardTitle>
                                </div>
                                <CardDescription>Experience match: {matchAnalysis.experienceMatch}%</CardDescription>
                            </CardHeader>
                            <div className="grid md:grid-cols-2 gap-6">
                                <Card>
                                    <CardContent className="pt-6">
                                        <div className="text-2xl font-bold text-slate-900 mb-1">{matchAnalysis.requiredExperience}</div>
                                        <p className="text-slate-600">Required</p>
                                    </CardContent>
                                </Card>
                                <Card>
                                    <CardContent className="pt-6">
                                        <div className="text-2xl font-bold text-slate-900 mb-1">{matchAnalysis.yourExperience}</div>
                                        <p className="text-emerald-600 font-medium">Your Experience</p>
                                    </CardContent>
                                </Card>
                            </div>
                        </div>

                        {/* Features Needed */}
                        <div>
                            <CardHeader className="pb-4">
                                <div className="flex items-center gap-3">
                                    <Trophy className="w-6 h-6 text-indigo-600" />
                                    <CardTitle>Key Features This Job Needs</CardTitle>
                                </div>
                            </CardHeader>
                            <div className="grid md:grid-cols-2 gap-4">
                                {matchAnalysis.featuresNeeded.map((feature, idx) => (
                                    <Badge key={idx} variant="secondary" className="text-lg py-3 px-4 h-auto justify-start">
                                        {feature}
                                    </Badge>
                                ))}
                            </div>
                        </div>

                        {/* Application Tips */}
                        <div>
                            <CardHeader className="pb-4">
                                <div className="flex items-center gap-3">
                                    <AlertTriangle className="w-6 h-6 text-amber-600" />
                                    <CardTitle>Application Tips</CardTitle>
                                </div>
                            </CardHeader>
                            <div className="space-y-3">
                                {matchAnalysis.tips.map((tip, idx) => (
                                    <div key={idx} className="flex gap-3 p-4 bg-slate-50 rounded-xl">
                                        <CheckCircle className="w-5 h-5 text-emerald-500 mt-0.5 flex-shrink-0" />
                                        <p>{tip}</p>
                                    </div>
                                ))}
                            </div>
                            <div className="mt-6 pt-6 border-t border-slate-200">
                                <Button asChild size="lg" className="w-full rounded-2xl h-12">
                                    <Link to={`/jobs/${job.id}`}>
                                        Continue to Job Details & Apply
                                    </Link>
                                </Button>
                            </div>
                        </div>
                    </CardContent>
                </Card>
            </div>
        </div>
    );
};

export default JobMatchDetail;

