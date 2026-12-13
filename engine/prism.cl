// Restrained lens dispersion. Coordinates clamp to the last valid photosite.
__kernel void prism(__global const uchar *src, __global uchar *out,
                    int width, int offset, float amount) {
    int p=get_global_id(0), x=p%width;
    int left=3*(p-min(offset,x)), right=3*(p+min(offset,width-x-1));
    out[3*p]=convert_uchar_sat_rte(mix((float)src[3*p],(float)src[left],amount));
    out[3*p+1]=src[3*p+1];
    out[3*p+2]=convert_uchar_sat_rte(mix((float)src[3*p+2],(float)src[right+2],amount));
}
